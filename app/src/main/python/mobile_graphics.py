"""Bounded mobile photography, material layers and typed asset jobs.
All processing uses immutable snapshots and the existing single-worker queue.
"""
import base64, copy, hashlib, io, json, math, re, time, threading, uuid, zipfile
from pathlib import Path
from PIL import Image, ImageOps, ImageDraw
from livery.engine import GLB, png, settings
from livery.advanced import bake
from livery.graphics import blueprint, card
from livery.rendering import Preview, VIEWS, sheet
from livery.jobs import BakeQueue, Cancelled
from livery.workspace import validate_export
from livery.fleet import atomic
from livery.assist import select
from livery.preview_cache import PreviewCache

MiB=1024**2
MAPS=('baseColor','roughness','metallic','normal','emissive')
ENVIRONMENTS=('transparent','studio','runway','hangar','dusk','photo','showroom','reflection','auto-showroom','garage')
PHOTO_PRESETS={'Game portrait':{'view':'three-quarter','environment':'transparent'},'Studio profile':{'view':'left','environment':'studio'},'Runway':{'view':'front','environment':'runway'},'Hangar':{'view':'three-quarter','environment':'hangar'},'Dusk':{'view':'three-quarter','environment':'dusk'},'Top view':{'view':'top','environment':'transparent'},'Premium showroom':{'view':'three-quarter','environment':'showroom','lightAzimuth':-40,'lightElevation':55,'ambient':.58,'exposure':1.15,'cardStyle':'collector'},'Dark reflection':{'view':'three-quarter','environment':'reflection','lightAzimuth':25,'lightElevation':45,'ambient':.27,'exposure':1.2,'cardStyle':'neon'},'Collector portrait':{'view':'left','environment':'reflection','cardStyle':'collector','zoom':1.1}}
PHOTO_PRESETS.update({'Automotive showroom':{'view':'three-quarter','environment':'auto-showroom','studioLighting':True,'cardStyle':'car-show','exposure':1.1},'Classic garage':{'view':'left','environment':'garage','studioLighting':True,'cardStyle':'car-show','ambient':.4}})
ASSET_TYPES=('photo','card','blueprint','contact','package','texture','comparison')

def number(v,lo,hi):
    v=float(v)
    if not math.isfinite(v) or not lo<=v<=hi:raise ValueError('Value outside allowed range')
    return v

def safe_name(v):
    return re.sub(r'[^A-Za-z0-9_.-]+','-',str(v))[:75].strip('.-') or 'aircraft'

def image_data(value,cap=1024):
    if not isinstance(value,str) or len(value)>6*MiB:raise ValueError('Image data exceeds mobile limit')
    raw=base64.b64decode(value.split(',',1)[-1],validate=True)
    if len(raw)>4*MiB:raise ValueError('Image upload limit: 4 MiB')
    with Image.open(io.BytesIO(raw)) as im:
        if im.format not in ('PNG','JPEG','WEBP') or max(im.size)>cap or min(im.size)<1:raise ValueError(f'Use PNG, JPEG or WebP up to {cap}px')
        return im.convert('RGBA')

def normalize_image(value,cap=1024):return base64.b64encode(png(image_data(value,cap))).decode('ascii')

def pair_material(g,material,mesh):
    material=int(material);mesh=int(mesh)
    if not 0<=material<len(g.doc.get('materials',[])) or not 0<=mesh<len(g.doc.get('meshes',[])):raise ValueError('Invalid material target')
    pi=next((i for i,p in enumerate(g.doc['meshes'][mesh]['primitives']) if p.get('material')==material),None)
    if pi is None:raise ValueError('Invalid mesh/material pair')
    return material,mesh,pi

def material_layers(g,report,q,resolution):
    groups=select(report,q['chosen']);options=q.get('options',{});pbr={};adj={};imported=None
    for k in ('roughness','metallic','normal_strength'):
        if k in options:pbr[k]=number(options[k],0,4 if k=='normal_strength' else 1)
    for k in ('roughness_image','metallic_image','normal_image'):
        if options.get(k):pbr[k]=normalize_image(options[k],min(1024,resolution))
    for k in ('brightness','contrast','saturation'):
        if k in options:adj[k]=number(options[k],0,3)
    if options.get('base_image'):imported=normalize_image(options['base_image'],min(1024,resolution))
    finish=options.get('finish','Original')
    if not (pbr or adj or imported or finish!='Original'):raise ValueError('Choose at least one material adjustment')
    out=[]
    for mat,meshes in groups.items():
        if 'normal_strength' in pbr and 'normal_image' not in pbr and 'normalTexture' not in g.doc['materials'][mat]:raise ValueError('Import a normal map first for this material')
        s=settings({'pattern':'Solid','resolution':resolution,'finish':finish,'opacity':100});l={'name':str(q.get('name','Material edit'))[:100],'enabled':True,'material':mat,'meshes':meshes,'settings':s,'mode':'UV','zone':'All','strokes':[],'materialEdit':copy.deepcopy(pbr)}
        if adj:l['adjustment']=adj
        if imported:l['imported']=imported
        out.append(l)
    return out

def graphics_budget(layers):
    total=sum(len(l.get('imported') or '')+len(l.get('mask') or '')+sum(len(v) for k,v in (l.get('materialEdit') or {}).items() if k.endswith('_image') and isinstance(v,str)) for l in layers)
    if total>8*MiB:raise ValueError('Combined embedded material maps exceed 8 MiB')
    for l in layers:
        opts=l.get('materialEdit')
        if opts is None:continue
        if not isinstance(opts,dict) or set(opts)-{'roughness','metallic','normal_strength','roughness_image','metallic_image','normal_image'}:raise ValueError('Invalid material layer')
        for k,v in opts.items():
            if k.endswith('_image'):image_data(v)
            else:number(v,0,4 if k=='normal_strength' else 1)

def material_map(g,mat,kind):
    if kind not in MAPS:raise ValueError('Unknown texture channel')
    m=g.doc['materials'][mat];p=m.get('pbrMetallicRoughness',{})
    info=m.get('emissiveTexture') if kind=='emissive' else m.get('normalTexture') if kind=='normal' else p.get('baseColorTexture') if kind=='baseColor' else p.get('metallicRoughnessTexture')
    im=g.image(g.doc['textures'][info['index']]['source']) if info else None
    if kind=='emissive':
        if im is None:raise ValueError('No emissive map on this material')
        return im
    if kind in ('roughness','metallic'):
        factor=p.get(kind+'Factor',1);channel=im.getchannel('G' if kind=='roughness' else 'B') if im else Image.new('L',(64,64),255)
        return channel.point(lambda x:round(x*factor))
    if kind=='normal':
        if im is None:raise ValueError('No normal map on this material')
        return im
    if im is None:im=Image.new('RGBA',(64,64),'white')
    # Export the actual base-color image; factors are reported separately.
    return im

def photo_options(q,cap):
    view=q.get('view','three-quarter')
    if view=='custom':view=[number(q.get('azimuth',42),-360,360),number(q.get('elevation',25),-90,90)]
    elif view not in VIEWS:raise ValueError('Invalid camera view')
    size=int(q.get('size',512));allowed=(256,384,512,768,1024,1536,2048)
    if size not in allowed or size>cap:raise ValueError(f'Photo width exceeds profile limit ({cap}px)')
    env=q.get('environment','transparent');forward=q.get('forward','+Z')
    if env not in ENVIRONMENTS or forward not in ('+X','-X','+Z','-Z'):raise ValueError('Invalid environment or orientation')
    az=math.radians(number(q.get('lightAzimuth',-35),-360,360));el=math.radians(number(q.get('lightElevation',55),5,90))
    lighting={'direction':[math.sin(az)*math.cos(el),math.sin(el),math.cos(az)*math.cos(el)],'ambient':number(q.get('ambient',.46),0,1),'exposure':number(q.get('exposure',1),.25,2)}
    enhanced=q.get('studioLighting',False)
    if type(enhanced) is not bool:raise ValueError('Invalid studio lighting toggle')
    lighting.update(studioLighting=enhanced,reflectionStrength=number(q.get('reflectionStrength',.8),0,1),environmentRotation=number(q.get('environmentRotation',0),-180,180),photoBloom=number(q.get('photoBloom',0),0,1))
    composition={'zoom':number(q.get('zoom',1),.5,2),'x':number(q.get('x',0),-.35,.35),'y':number(q.get('y',0),-.35,.35)}
    bg=q.get('background','');
    if env=='photo' and not re.fullmatch('[0-9a-f]{64}',bg):raise ValueError('Import and choose a background image')
    return {'view':view,'size':size,'environment':env,'forward':forward,'lighting':lighting,'composition':composition,'background':bg if env=='photo' else ''}

class GraphicsLibrary:
    def __init__(self,root):self.root=Path(root);self.path=self.root/'graphics-library.json';self.images=self.root/'backgrounds';self.cache=PreviewCache(self.root/'photo-cache',32*MiB)
    def read(self):
        try:return json.loads(self.path.read_text())
        except (OSError,ValueError):return {'photos':[],'exports':[],'backgrounds':[]}
    def upload(self,raw,name):
        im=image_data(base64.b64encode(raw).decode(),2048);data=png(im)
        if len(data)>8*MiB:raise ValueError('Background PNG too large')
        k=hashlib.sha256(data).hexdigest();d=self.read()
        if not any(x['id']==k for x in d['backgrounds']):
            if len(d['backgrounds'])>=12 or sum(x['bytes'] for x in d['backgrounds'])+len(data)>32*MiB:raise ValueError('Background library full; remove unused images')
            self.images.mkdir(parents=True,exist_ok=True);atomic(self.images/(k+'.png'),data);d['backgrounds'].append({'id':k,'name':str(name)[:80],'bytes':len(data)})
            atomic(self.path,json.dumps(d).encode())
        return {'id':k,'library':d}
    def background(self,k):
        if not re.fullmatch('[0-9a-f]{64}',k):raise ValueError('Invalid background')
        return (self.images/(k+'.png')).read_bytes()
    def change(self,q,cap):
        d=self.read();action=q['action'];kind=q.get('kind','photos')
        if action=='delete-background':
            k=q['id'];self.background(k);d['backgrounds']=[x for x in d['backgrounds'] if x['id']!=k];(self.images/(k+'.png')).unlink();
        elif kind in ('photos','exports'):
            if action=='delete':d[kind]=[x for x in d[kind] if x['name']!=q['name']]
            elif action=='save':
                value=q['value'];photo_options(value,cap);safe=asset_options(value,cap);name=str(q['name']).strip()[:80]
                if not name:raise ValueError('Enter a preset name')
                # Store only explicit UI fields; normalized values are checked at use.
                keys=('view','azimuth','elevation','size','environment','forward','lightAzimuth','lightElevation','ambient','exposure','studioLighting','reflectionStrength','environmentRotation','photoBloom','zoom','x','y','background','filename','views','includeTextures','includeCard','includeBlueprint','includeContact','includeGLB','title','subtitle','source','cardStyle')
                clean={k:value[k] for k in keys if k in value};d[kind]=[{'name':name,'value':clean}]+[x for x in d[kind] if x['name']!=name];d[kind]=d[kind][:24]
            else:raise ValueError('Unknown preset action')
        else:raise ValueError('Unknown preset category')
        atomic(self.path,json.dumps(d,allow_nan=False).encode());return d

def asset_options(q,cap):
    out=photo_options(q,cap);kind=q.get('kind','photo');source=q.get('source','current');views=q.get('views',['three-quarter','left','top'])
    if kind not in ASSET_TYPES or source not in ('original','current'):raise ValueError('Invalid graphics job')
    if not isinstance(views,list) or not 1<=len(views)<=7 or any(v not in VIEWS for v in views):raise ValueError('Choose 1–7 standard views')
    out.update(kind=kind,source=source,filename=safe_name(q.get('filename','aircraft')),views=list(dict.fromkeys(views)),title=str(q.get('title','Aircraft'))[:80],subtitle=str(q.get('subtitle','Rebel Livery Studio'))[:100])
    for k in ('includeTextures','includeCard','includeBlueprint','includeContact','includeGLB'):out[k]=bool(q.get(k,True))
    out['cardStyle']=q.get('cardStyle','standard')
    if out['cardStyle'] not in ('standard','collector','neon','collection','car-show'):raise ValueError('Invalid card layout')
    if kind in ('texture','comparison'):out.update(material=int(q['material']),mesh=int(q['mesh']),map=q.get('map','baseColor'))
    return out

class GraphicsQueue(BakeQueue):
    def submit_asset(self,name,mime,filename,runner):
        with self.lock:
            if self.closed:raise ValueError('Queue is closed')
            self._prune()
            if any(j['state'] in ('queued','running','cancelling') for j in self.jobs.values()):raise ValueError('Finish or cancel the active job')
            k=uuid.uuid4().hex;self.jobs[k]={'id':k,'name':name[:180],'state':'queued','stage':'Queued','progress':0,'updated':time.time(),'cancel':threading.Event(),'asset':True,'mime':mime,'filename':filename}
            self.pool.submit(self._asset,k,runner);return self.status(k)
    def _asset(self,k,runner):
        path=self.root/(k+'.glb') # reuse inherited bounded disk storage and cleanup; MIME is separate
        def update(stage,progress):
            with self.lock:
                j=self.jobs[k]
                if j['cancel'].is_set():raise Cancelled()
                j.update(state='running',stage=stage,progress=max(j['progress'],min(99,int(progress))),updated=time.time())
        try:
            update('Preparing graphics',1);data=runner(update);update('Writing graphics result',97)
            if not data or len(data)>128*MiB:raise ValueError('Asset exceeds 128 MiB output limit')
            atomic(path,data)
            with self.lock:
                if sum(p.stat().st_size for p in self.root.iterdir() if p.suffix in ('.json','.glb'))>768*MiB:raise ValueError('Job result storage full')
                if self.jobs[k]['cancel'].is_set():raise Cancelled()
                self.jobs[k].update(state='done',stage='Ready to download',progress=100,updated=time.time())
        except Exception as e:
            path.unlink(missing_ok=True)
            with self.lock:
                cancelled=isinstance(e,Cancelled) or self.jobs[k]['cancel'].is_set();self.jobs[k].update(state='cancelled' if cancelled else 'failed',stage='Cancelled' if cancelled else 'Failed',error='' if cancelled else str(e),updated=time.time())

def produce(g,layers,decode,opts,background,cache,progress):
    original=g;kind=opts['kind'];size=opts['size'];forward=opts['forward'];progress('Preparing source snapshot',3)
    # No draft job result is used: current means a fresh bake of committed layers.
    if opts['source']=='current' and layers and any(l.get('enabled',True) and l.get('group_enabled',True) for l in layers):
        data,_,_=bake(g,layers,decode,progress=lambda s,p:progress(s,3+p*.40));g=GLB(data);validate_export(g,original)
    progress('Preparing graphics',45)
    if kind in ('texture','comparison'):
        mat,mesh,pi=pair_material(original,opts['material'],opts['mesh']);after=g.doc['meshes'][mesh]['primitives'][pi]['material'];img=material_map(g,after,opts['map'])
        if kind=='texture':return png(img)
        try:a=material_map(original,mat,opts['map'])
        except ValueError:a=Image.new('RGBA',(64,64),'#303c46')
        return png(sheet([('Original',a,'Source texture'),('Current',img,'Committed material')],'Material comparison'))
    # CPU renderer has approximate lighting, not full PBR. Bound both model complexity and image allocation.
    model_key=hashlib.sha256(g.binary);model_key.update(json.dumps(g.doc,sort_keys=True).encode());model_key=model_key.hexdigest()
    preview=None;photo=Image.open(io.BytesIO(background)).convert('RGBA') if background else None
    if kind!='blueprint':preview=Preview(g,texture_cap=min(1024,size))
    def render(view=None,env=None,step=50):
        progress('Rendering '+str(view or opts['view']),step)
        v=opts['view'] if view is None else view;e=opts['environment'] if env is None else env
        key={'graphicsV':8,'sha':model_key,'view':v,'environment':e,'size':size,'forward':forward,'lighting':opts['lighting'],'composition':opts['composition'],'background':opts['background']}
        data=cache.get(key,lambda:png(preview.render(v,size,forward,e,photo,lighting=opts['lighting'],composition=opts['composition'],checkpoint=lambda:progress('Rendering triangles',step))))
        return Image.open(io.BytesIO(data)).convert('RGBA')
    template={'name':opts['title'],'subtitle':opts['subtitle'],'forward':forward}
    if opts['cardStyle']!='standard':
        template.update(background='#161824' if opts['cardStyle']=='neon' else '#211b13',foreground='#92f8ef' if opts['cardStyle']=='neon' else '#f4d28c')
    if opts['cardStyle']=='collection':
        from livery.workshop import RARITIES,RARITY_COLORS
        active={pr.get('material') for mesh in g.doc.get('meshes',[]) for pr in mesh['primitives']}
        tag=next((g.doc['materials'][i].get('extras',{}).get('rebelWorkshop') for i in sorted(x for x in active if x is not None) if g.doc['materials'][i].get('extras',{}).get('rebelWorkshop')),None) or {}
        rarity=tag.get('rarity','Common');template.update(background='#151b26',foreground=RARITY_COLORS[RARITIES.index(rarity)] if rarity in RARITIES else '#9ca3af',subtitle=(str(tag.get('collection') or 'Collector')+' / '+rarity+' / '+opts['subtitle'])[:100])
    if opts['cardStyle']=='car-show':template.update(background='#18212b',foreground='#f0cb84',subtitle=('CUSTOM PAINT SHOW / '+opts['subtitle'])[:100])
    def make_card(im):
        out=card(g,im,template)
        if opts['cardStyle']!='standard':
            draw=ImageDraw.Draw(out);ink=template['foreground'];draw.rounded_rectangle((9,9,out.width-10,out.height-10),radius=12,outline=ink,width=3);draw.line((28,70,out.width-28,70),fill=ink,width=2);draw.line((28,548,out.width-28,548),fill=ink,width=2)
        return out
    if kind=='photo':return png(render())
    if kind=='card':return png(make_card(render(env='transparent')))
    if kind=='blueprint':return png(blueprint(g,max(320,size),forward,checkpoint=lambda:progress('Drawing geometry',65)))
    entries=[]
    if kind=='contact':
        for i,v in enumerate(opts['views']):entries.append((v,render(v,'transparent',48+int(45*i/len(opts['views']))),'Orthographic preview'))
        return png(sheet(entries,opts['title']))
    buf=io.BytesIO();files=[];total=0;map_files={}
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        def put(name,data):
            nonlocal total
            total+=len(data)
            if total>128*MiB:raise ValueError('Package exceeds mobile output budget; select fewer assets or reduce resolution')
            z.writestr(name,data);files.append(name)
        name=opts['filename']
        if opts['includeGLB']:
            from livery.engine import encode
            put(name+'.glb',encode(g.doc,g.binary,g.other));validate_export(g,original)
        for i,v in enumerate(opts['views']):
            im=render(v,'transparent',48+int(34*i/len(opts['views'])));put('photos/'+name+'-'+v+'.png',png(im))
            if opts['includeContact']:
                im.thumbnail((320,240));entries.append((v,im,'Orthographic preview'))
        if opts['includeCard']:put('photos/'+name+'-card.png',png(make_card(render('three-quarter','transparent',83))))
        if opts['includeBlueprint']:put('photos/'+name+'-blueprint.png',png(blueprint(g,max(320,size),forward,checkpoint=lambda:progress('Drawing blueprint',86))))
        if entries:put('photos/'+name+'-contact.png',png(sheet(entries,opts['title'])))
        if opts['includeTextures']:
            used=sorted({p['material'] for m in g.doc['meshes'] for p in m['primitives'] if 'material' in p});seen={}
            for mat in used:
                progress('Exporting material textures',90)
                for kind in MAPS:
                    try:im=material_map(g,mat,kind)
                    except ValueError:continue
                    data=png(im);digest=hashlib.sha256(data).hexdigest();key=(kind,digest)
                    if key not in seen:
                        seen[key]=f'textures/material-{mat}-{kind}.png';put(seen[key],data)
                    map_files[f'{mat}:{kind}']=seen[key]
        z.writestr('manifest.json',json.dumps({'version':'0.9.0','source':opts['source'],'renderer':'Approximate CPU orthographic; not full PBR','lighting':opts['lighting'],'files':files,'materialFactors':g.doc.get('materials',[]),'textureFiles':map_files,'geometryValidation':validate_export(g,original),'asset':g.doc.get('asset',{})},indent=2))
    return buf.getvalue()
