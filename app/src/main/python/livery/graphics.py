"""v0.6 graphics workbench: isolated documents, PBR map editing and asset export."""
import copy, io, json, math, os, shutil, subprocess, tempfile, zipfile, hashlib, platform
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter
from .engine import GLB, encode, png
from .advanced import Scene, accessor
from .rendering import Preview, VIEWS


def components(g):
    result=[]
    for mi,m in enumerate(g.doc.get('meshes',[])):
        names=' '.join([m.get('name',''),*[n.get('name','') for n in g.doc.get('nodes',[]) if n.get('mesh')==mi]])
        name=names.lower(); kind='Unclassified'
        for label,words in [('Cockpit/glass',('canopy','cockpit','glass','hud')),('Landing gear',('gear','wheel','tire')),('Exhaust/engine',('exhaust','nozzle','engine')),('Tail',('tail','stabilizer','rudder')),('Wing',('wing','aileron','flap')),('Airframe',('airframe','fuselage','body','hull'))]:
            if any(w in name for w in words):kind=label;break
        for pi,p in enumerate(m['primitives']):
            mat=p.get('material'); material=g.doc.get('materials',[])[mat] if mat is not None else {}
            category='Cockpit/glass' if kind=='Unclassified' and material.get('alphaMode')=='BLEND' else kind
            result.append({'mesh':mi,'primitive':pi,'material':mat,'name':names.strip() or f'Mesh {mi}','category':category,'basis':'mesh/node name or transparency; verify manually'})
    return result


def _image(g,info):
    return g.image(g.doc['textures'][info['index']]['source']) if info else None


def edit_material(g,material,meshes,options,decode=lambda _:None):
    """Edit selected meshes only; never modify original texture objects or UV sets.
    Masks and replacement maps are expressed in the target map's own UV space.
    """
    d=copy.deepcopy(g.doc); b=bytearray(g.binary); chosen=set(meshes)
    if not 0<=material<len(d.get('materials',[])) or not chosen or not chosen<={u['mesh'] for u in g.usages(material)}:raise ValueError('Select valid material meshes')
    m=copy.deepcopy(d['materials'][material]); p=m.setdefault('pbrMetallicRoughness',{}); resolution=int(options.get('resolution',0))
    if resolution not in (0,512,1024,2048,4096,8192):raise ValueError('Invalid map resolution')
    def scalar(key,default,lo=0,hi=1):
        v=float(options.get(key,default))
        if not math.isfinite(v) or not lo<=v<=hi:raise ValueError(f'Invalid {key}')
        return v
    def texture(im,old,name):
        data=png(im);b.extend(b'\0'*(-len(b)%4));offset=len(b);b.extend(data);views=d.setdefault('bufferViews',[]);views.append({'buffer':0,'byteOffset':offset,'byteLength':len(data)});images=d.setdefault('images',[]);images.append({'bufferView':len(views)-1,'mimeType':'image/png','name':name});ts=d.setdefault('textures',[]);t={'source':len(images)-1}
        if old:
            prev=d['textures'][old['index']]
            if 'sampler' in prev:t['sampler']=prev['sampler']
        ts.append(t);return {**(old or {}),'index':len(ts)-1}
    def dims(old,im):
        base=im.size if im else old.size if old else (512,512)
        return tuple(max(1,round(x*resolution/max(base))) for x in base) if resolution else base
    mask=decode(options['mask']) if options.get('mask') else None
    def blend(old,new):
        return Image.composite(new,old,mask.convert('L').resize(new.size,Image.Resampling.BILINEAR)) if mask else new
    if any(k in options for k in ('roughness','metallic','roughness_image','metallic_image')):
        info=p.get('metallicRoughnessTexture');old=_image(g,info);ri=decode(options['roughness_image']) if options.get('roughness_image') else None;mi=decode(options['metallic_image']) if options.get('metallic_image') else None;size=dims(old,ri or mi);old=old.resize(size) if old else Image.new('RGBA',size,'white');channels=list(old.split()); new=list(channels)
        # Bake existing scalar factors into channels before replacing one channel.
        for i,key,im in [(1,'roughness',ri),(2,'metallic',mi)]:
            factor=float(p.get(key+'Factor',1));channels[i]=channels[i].point(lambda x:round(x*factor));new[i]=im.convert('L').resize(size,Image.Resampling.LANCZOS) if im else Image.new('L',size,round(scalar(key,factor)*255)) if key in options else channels[i];p[key+'Factor']=1
        p['metallicRoughnessTexture']=texture(blend(Image.merge('RGBA',channels),Image.merge('RGBA',new)),info,'Rebel metallic roughness')
    if options.get('normal_image') or 'normal_strength' in options:
        info=m.get('normalTexture');old=_image(g,info);new=decode(options['normal_image']) if options.get('normal_image') else None
        if new:
            size=dims(old,new);old=old.resize(size) if old else Image.new('RGBA',size,(128,128,255,255));m['normalTexture']=texture(blend(old,new.convert('RGBA').resize(size,Image.Resampling.LANCZOS)),info,'Rebel normal map')
        if 'normalTexture' in m:m['normalTexture']['scale']=scalar('normal_strength',m['normalTexture'].get('scale',1),0,4)
        else:raise ValueError('Import a normal map first')
    for info in (p.get('metallicRoughnessTexture'),m.get('normalTexture')):
        if info:
            uv=info.get('extensions',{}).get('KHR_texture_transform',{}).get('texCoord',info.get('texCoord',0))
            if any(f'TEXCOORD_{uv}' not in pr['attributes'] for mi in chosen for pr in d['meshes'][mi]['primitives'] if pr.get('material')==material):raise ValueError('Selected mesh lacks map UV channel')
    if 'glass_alpha' in options:
        p['baseColorFactor']=list(p.get('baseColorFactor',[1,1,1,1]));p['baseColorFactor'][3]=scalar('glass_alpha',1);m['alphaMode']='BLEND' if p['baseColorFactor'][3]<1 else 'OPAQUE'
    m['name']=m.get('name','Material')+' · Graphics';idx=len(d['materials']);d['materials'].append(m)
    for mi in chosen:
        for pr in d['meshes'][mi]['primitives']:
            if pr.get('material')==material:pr['material']=idx
    d['buffers'][0]['byteLength']=len(b);return encode(d,bytes(b),g.other),idx


def diagnostics():
    mem=None
    try:
        import psutil
        mem={'total':psutil.virtual_memory().total,'available':psutil.virtual_memory().available,'process':psutil.Process().memory_info().rss}
    except ImportError:pass
    return {'platform':platform.platform(),'python':platform.python_version(),'memory':mem,'cpu_count':os.cpu_count(),'blender':shutil.which('blender'),'ffmpeg':shutil.which('ffmpeg'),'preview':'WebGL2 on client; CPU fallback'}


def blueprint(g,size=1920,forward='+Z',checkpoint=None):
    checkpoint=checkpoint or (lambda:None)
    if not 320<=size<=8192:raise ValueError('Invalid blueprint width')
    scene=Scene(g); w=size;h=round(w*.65);im=Image.new('RGB',(w,h),'#12283d');d=ImageDraw.Draw(im);grid=max(16,w//40)
    for x in range(0,w,grid):d.line((x,0,x,h),fill='#203f58')
    for y in range(0,h,grid):d.line((0,y,w,y),fill='#203f58')
    axes={'top':(0,2),'side':(2,1),'front':(0,1)} if forward.endswith('Z') else {'top':(2,0),'side':(0,1),'front':(2,1)}
    for j,(name,ax) in enumerate(axes.items()):
        x=(j+.5)*w/3;y=h*.48;scale=w*.29
        for _,p,pos,ids in scene.parts:
            q=scene.normalized(pos)[:,list(ax)]*scale;q[:,0]+=x;q[:,1]=y-q[:,1]
            for i,tri in enumerate(ids):
                if i%256==0:checkpoint()
                a=[tuple(v) for v in q[tri]];d.line(a+[a[0]],fill='#7bb0cf',width=max(1,w//2400))
        d.text((int(x-w/7),int(h*.84)),name.upper(),font=ImageFont.load_default(size=max(12,w//80)),fill='#d2eaf8')
    d.text((w//35,h//30),'ORTHOGRAPHIC / MODEL GEOMETRY',font=ImageFont.load_default(size=max(14,w//60)),fill='white');return im


def card(g,im,template):
    name=str(template.get('name','Aircraft'))[:80];subtitle=str(template.get('subtitle','Rebel Livery Studio'))[:100];bg=template.get('background','#182531');fg=template.get('foreground','#f0f4f6');w=1000;h=680;out=Image.new('RGB',(w,h),bg);d=ImageDraw.Draw(out);a=im.convert('RGBA');a.thumbnail((940,480));out.paste(a,((w-a.width)//2,75),a);d.text((30,20),name,fill=fg,font=ImageFont.load_default(size=32));d.text((30,570),subtitle,fill=fg,font=ImageFont.load_default(size=22));sc=Scene(g);d.text((30,620),f'{len(g.doc.get("meshes",[]))} meshes  |  {sum(len(i) for _,_,_,i in sc.parts):,} triangles  |  model units: '+ ' × '.join(f'{x:.2f}' for x in sc.span),fill=fg,font=ImageFont.load_default(size=18));return out


def specification_sheet(g,template):
    im=Image.new('RGB',(1200,840),template.get('background','#182531'));d=ImageDraw.Draw(im);fg=template.get('foreground','#f0f4f6');d.text((35,25),str(template.get('name','Aircraft'))[:80],fill=fg,font=ImageFont.load_default(size=32));d.text((35,75),str(template.get('subtitle','Model specification'))[:100],fill=fg,font=ImageFont.load_default(size=21));bp=blueprint(g,1100,template.get('forward','+Z'));bp.thumbnail((1130,460));im.paste(bp,((1200-bp.width)//2,110));sc=Scene(g);details=[f'Meshes: {len(g.doc.get("meshes",[]))}',f'Triangles: {sum(len(ids) for _,_,_,ids in sc.parts):,}',f'Materials: {len(g.doc.get("materials",[]))}',f'Model bounds: '+ ' × '.join(f'{v:.3f}' for v in sc.span)+' model units','Geometry statistics only; no real aircraft performance data inferred.'];
    for i,line in enumerate(details):d.text((35,600+i*39),line,fill=fg,font=ImageFont.load_default(size=20))
    return im


def render_blender(data,options):
    executable=shutil.which('blender')
    if not executable:raise ValueError('Blender not found on PATH; install Blender or select CPU preview')
    with tempfile.TemporaryDirectory() as td:
        root=Path(td);(root/'model.glb').write_bytes(data);(root/'settings.json').write_text(json.dumps(options));script=Path(__file__).with_name('blender_render.py');r=subprocess.run([executable,'-b','-t','4','--python-exit-code','1','--python',str(script),'--',str(root)],capture_output=True,timeout=900)
        if r.returncode or not (root/'render.png').exists():raise ValueError('Blender render failed: '+r.stderr.decode(errors='replace')[-1000:]+r.stdout.decode(errors='replace')[-1000:])
        return (root/'render.png').read_bytes()


def package(g,options):
    size=int(options.get('size',640));frames=int(options.get('frames',12));forward=options.get('forward','+Z');kind=options.get('kind','assets');environment=options.get('environment','transparent')
    if not 96<=size<=2048 or not 4<=frames<=36:raise ValueError('CPU asset width 96–2048; 4–36 frames')
    p=Preview(g);buf=io.BytesIO();manifest={'version':'0.6.1','renderer':'CPU preview','files':[]};
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        def put(name,data):z.writestr(name,data);manifest['files'].append(name)
        if kind in ('gif','mp4'):
            imgs=[p.render((i*360/frames,20),size,forward,environment) for i in range(frames)]
            if kind=='gif':
                f=io.BytesIO();imgs[0].save(f,format='GIF',save_all=True,append_images=imgs[1:],duration=100,loop=0,disposal=2);put('turntable.gif',f.getvalue())
            else:
                ff=shutil.which('ffmpeg')
                if not ff:raise ValueError('FFmpeg not found on PATH')
                with tempfile.TemporaryDirectory() as td:
                    for i,im in enumerate(imgs):
                        bg=Image.new('RGB',im.size,'#182531');bg.paste(im,(0,0),im);bg.save(Path(td)/f'{i:03}.png')
                    dst=Path(td)/'turntable.mp4';subprocess.run([ff,'-v','error','-y','-framerate','10','-i',str(Path(td)/'%03d.png'),'-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-c:v','libx264','-pix_fmt','yuv420p',str(dst)],check=True,timeout=180,capture_output=True);put('turntable.mp4',dst.read_bytes())
        elif kind=='assets':
            for view in VIEWS:
                im=p.render(view,size,forward,'transparent');put(view+'.png',png(im));
                if view=='three-quarter':hero=im
            silhouette=Image.new('RGBA',hero.size,(0,0,0,255));silhouette.putalpha(hero.getchannel('A'));put('silhouette.png',png(silhouette));put('card.png',png(card(g,hero,options.get('template',{}))));put('specification-sheet.png',png(specification_sheet(g,{**options.get('template',{}),'forward':forward})));put('blueprint.png',png(blueprint(g,max(320,size),forward)));put('aircraft.glb',encode(g.doc,g.binary,g.other));put('specifications.json',json.dumps({'components':components(g),'modelUnits':p.scene.span.tolist(),'asset':g.doc.get('asset',{})},indent=2).encode())
        else:raise ValueError('Unknown asset package')
        z.writestr('manifest.json',json.dumps(manifest,indent=2))
    return buf.getvalue()
