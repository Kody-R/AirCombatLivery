"""Professional production: persistent catalog metadata, snapshots and batch packages."""
import copy, io, json, os, time, zipfile, re, threading
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from .fleet import atomic, uid, safe, digest, read_json, decode
from .engine import GLB, encode, png, settings, generate
from .advanced import bake
from .rendering import Preview, VIEWS
from .workspace import validate_export
from . import assist

DEFAULT_PROFILE={'name':'Game ready','resolution':0,'size':640,'angles':['three-quarter','left','top'],'environment':'transparent','columns':3,'naming':'{aircraft}-{serial}','folders':True,'optimize':True,'includeGLB':True}
CAMERAS={'Game profile':{'angles':['three-quarter','left','top'],'environment':'transparent'},'Studio catalog':{'angles':['three-quarter','left'],'environment':'studio'},'Technical views':{'angles':['top','left','front'],'environment':'transparent'},'Runway':{'angles':['three-quarter','front'],'environment':'runway'},'Hangar':{'angles':['three-quarter'],'environment':'hangar'},'Dusk':{'angles':['three-quarter'],'environment':'dusk'}}

def profile(raw):
    p={**DEFAULT_PROFILE,**raw};p['resolution']=int(p['resolution']);p['size']=int(p['size']);p['columns']=int(p['columns'])
    if p['resolution'] not in (0,512,1024,2048,4096) or p['size'] not in (320,640,1024,2048) or not 1<=p['columns']<=6:raise ValueError('Invalid output size or columns')
    if not isinstance(p['angles'],list) or not 1<=len(p['angles'])<=7 or not all(a in VIEWS for a in p['angles']):raise ValueError('Choose 1–7 valid camera angles')
    if p['environment'] not in ('transparent','studio','hangar','runway','dusk'):raise ValueError('Invalid environment')
    if not isinstance(p['naming'],str) or len(p['naming'])>160:raise ValueError('Invalid naming convention')
    # No format attribute access, traversal or arbitrary format specifiers.
    if re.search(r'[{}]',re.sub(r'\{(?:aircraft|serial|faction|squadron|index|livery)\}','',p['naming'])):raise ValueError('Unknown naming token')
    return p

def contact(entries,columns=3,title='Aircraft catalog'):
    cols=min(columns,max(1,len(entries)));im=Image.new('RGB',(cols*320,60+((len(entries)+cols-1)//cols)*250),'#14212d');d=ImageDraw.Draw(im);d.text((16,18),title[:90],fill='white',font=ImageFont.load_default(size=21))
    for i,(name,thumb,detail) in enumerate(entries):
        x=i%cols*320;y=60+i//cols*250;d.rounded_rectangle((x+6,y+4,x+314,y+244),8,fill='#243747');a=thumb.convert('RGBA');a.thumbnail((300,190));im.paste(a,(x+(320-a.width)//2,y+8),a);d.text((x+14,y+201),name[:36],fill='white',font=ImageFont.load_default(size=15));d.text((x+14,y+222),detail[:43],fill='#b4c7d6',font=ImageFont.load_default(size=12))
    return im

def optimize_glb(raw):
    """Lossless PNG compression, preserving every non-image byte and buffer view index.
    Conservative: skip models with extensions or overlapping buffer views."""
    g=GLB(raw);d=copy.deepcopy(g.doc);views=d.get('bufferViews',[])
    if d.get('extensionsUsed') or d.get('extensionsRequired') or g.other or any(v.get('extensions') for v in views):return raw
    spans=sorted((v.get('byteOffset',0),v.get('byteOffset',0)+v['byteLength'],i) for i,v in enumerate(views))
    if any(b>c for (_,b,_),(c,_,_) in zip(spans,spans[1:])):return raw
    used=set()
    for a in d.get('accessors',[]):
        if 'bufferView' in a:used.add(a['bufferView'])
        for k in ('indices','values'):
            if k in a.get('sparse',{}):used.add(a['sparse'][k]['bufferView'])
    images={}
    for im in d.get('images',[]):
        if 'bufferView' in im:images.setdefault(im['bufferView'],[]).append(im)
    binary=bytearray();cursor=0
    for start,end,i in spans:
        binary.extend(g.binary[cursor:start]);binary.extend(b'\0'*(-len(binary)%4));views[i]['byteOffset']=len(binary);old=g.binary[start:end];new=old
        if i not in used and i in images and all(im.get('mimeType')=='image/png' for im in images[i]):
            try:
                with Image.open(io.BytesIO(old)) as image:
                    # Skip PNGs with ancillary metadata or palette transparency.
                    if not image.info and image.mode in ('RGB','RGBA','L','LA'):
                        b=io.BytesIO();image.save(b,format='PNG',optimize=True);candidate=b.getvalue()
                        if len(candidate)<len(old):new=candidate
            except OSError:pass
        binary.extend(new);views[i]['byteLength']=len(new);cursor=end
    binary.extend(g.binary[cursor:]);d['buffers'][0]['byteLength']=len(binary);out=encode(d,bytes(binary),g.other)
    if len(out)>=len(raw):return raw
    h=GLB(out);validate_export(h)
    for i in range(len(views)):
        if i in used or i not in images:
            a=g.doc['bufferViews'][i];b=h.doc['bufferViews'][i];assert g.binary[a.get('byteOffset',0):a.get('byteOffset',0)+a['byteLength']]==h.binary[b.get('byteOffset',0):b.get('byteOffset',0)+b['byteLength']]
    return out

class Production:
    def __init__(self,fleet,workspace=None):self.f=fleet;self.workspace=workspace;self.path=fleet.root/'production.json';self.lock=fleet.lock
    def state(self):
        with self.lock:return read_json(self.path,{'collections':{},'membership':{},'favorites':[],'liveries':{},'profiles':{},'cameras':{}})
    def change(self,action,r):
        with self.lock:
            s=self.state();snap=self.f.snapshot();kind=r.get('kind');i=r.get('id') or uid()
            if action=='collection':s['collections'][i]={'id':i,'name':str(r['name'])[:100]}
            elif action=='move':
                if r['asset'] not in snap['assets'] and r['asset'] not in snap['variants']:raise ValueError('Unknown aircraft')
                if r['collection'] and r['collection'] not in s['collections']:raise ValueError('Unknown collection')
                s['membership'][r['asset']]=r['collection']
            elif action=='favorite':
                if r['id'] not in {*snap['assets'],*snap['variants'],*s['liveries']}:raise ValueError('Unknown favorite')
                s['favorites']=sorted(set(s['favorites'])^{r['id']})
            elif action=='save-profile':s['profiles'][i]={**profile(r),'id':i}
            elif action=='save-camera':
                p=profile(r);s['cameras'][i]={'id':i,'name':str(r['name'])[:100],'angles':p['angles'],'environment':p['environment'],'size':p['size']}
            elif action=='save-livery':
                asset=r.get('asset','');layers=r.get('layers',[]);req=r.get('request',{});marks=r.get('markingTemplates',[])
                if not isinstance(layers,list) or len(layers)>32 or not isinstance(marks,list) or len(marks)>32:raise ValueError('Invalid layer or marking template list')
                if layers or marks:
                    if asset not in snap['assets']:raise ValueError('Exact layers and markings require source aircraft')
                    from .workspace import preflight
                    if layers and preflight(GLB(self.f.source(asset)),layers)['errors']:raise ValueError('Invalid exact layers')
                req={**req,'settings':settings(req.get('settings',{}))};old=s['liveries'].get(i,{});revs=old.get('revisions',[])
                if old:revs=[{k:v for k,v in old.items() if k!='revisions'},*revs][:20]
                s['liveries'][i]={'id':i,'name':str(r['name'])[:100],'asset':asset,'request':req,'layers':layers,'markingTemplates':marks,'revisions':revs,'updated':time.time()}
            else:raise ValueError('Unknown metadata operation')
            atomic(self.path,json.dumps(s,ensure_ascii=False).encode());return s
    def submit(self,r):
        snap=self.f.snapshot();s=self.state();p=profile(r.get('profile',{}));mode=r.get('mode','assets');lid=r.get('livery');livery=s['liveries'].get(lid) if lid else None
        if lid and not livery:raise ValueError('Unknown livery')
        if mode not in ('assets','scan','thumbs','fleet','backup'):raise ValueError('Unknown production mode')
        members=[];faction={};squad={}
        if mode=='fleet':
            squad=snap['squadrons'].get(r.get('squadron'))
            if not squad or not squad.get('roster'):raise ValueError('Select a nonempty squadron')
            faction=snap['factions'][squad['faction']]
            for m in squad['roster']:members.append({'id':m['asset'],'serial':m['serial'],'tail':m['tail'],'record':snap['assets'][m['asset']]})
            if not livery:
                camo={**faction.get('camouflage',{}),**squad.get('camouflage',{})};livery={'name':squad['name'],'request':{'settings':settings(camo),'markings':bool(squad.get('autoIdentity'))},'layers':[],'asset':''}
        elif mode=='backup':members=[{'id':'backup'}]
        else:
            for i in dict.fromkeys(r.get('assets',[])):
                rec=snap['assets'].get(i) or snap['variants'].get(i)
                if rec is None:raise ValueError('Unknown aircraft')
                members.append({'id':i,'record':rec,'parent':snap['assets'].get(rec.get('asset'),rec)})
        if not 1<=len(members)<=100:raise ValueError('Select 1–100 aircraft')
        return self.f.submit({'kind':'production','members':members,'mode':mode,'profile':p,'livery':livery,'faction':faction,'squadron':squad,'created':time.time()})
    def storage(self):
        return {n:sum(p.stat().st_size for p in (self.f.root/n).glob('*') if p.is_file()) for n in ('originals','variants','thumbs','exports','cache')} | {'checkpoints':sum(p.stat().st_size for p in (self.f.root/'checkpoints').rglob('*') if p.is_file())}
    def backup(self,z):
        # Snapshot metadata under the catalog lock; no originals are modified.
        with self.lock:
            for p in [self.f.path,self.path,self.f.root/'recovery.json']:
                if p.is_file():z.write(p,'fleet/'+p.name)
            for folder in ('originals','variants','thumbs'):
                for p in (self.f.root/folder).glob('*'):
                    if p.is_file() and p.suffix in ('.glb','.png'):z.write(p,'fleet/'+folder+'/'+p.name)
            if self.workspace:
                for p in self.workspace.root.rglob('*'):
                    if p.is_file() and not p.is_symlink() and p.suffix in ('.json','.glb','.png','.livery'):z.write(p,'workspace/'+p.relative_to(self.workspace.root).as_posix())
        library=Path(os.environ.get('REBEL_LIBRARY_PATH',Path.home()/'.rebel_livery_studio'/'library.json'))
        if library.is_file():z.write(library,'library.json')
        z.writestr('RESTORE.txt','Close the app. Extract into a NEW data directory; review before replacing existing data. Completed exports and caches are excluded. Interrupted jobs may be restarted. Workspace writes during archive are not transactionally frozen.')

def run_job(f,i,req,stop):
    p=req['profile'];mode=req['mode'];tmp=f.root/'exports'/(i+'.tmp');manifest=[];entries=[];livery=req.get('livery');fac=req.get('faction',{});sq=req.get('squadron',{})
    checkpoint=f.root/'checkpoints'/i;checkpoint.mkdir(parents=True,exist_ok=True)
    try:
        if mode=='backup':
            with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
                from .workspace import Workspace
                Production(f,Workspace()).backup(z);f.update(i,done=1)
        else:
            for n,m in enumerate(req['members']):
                if stop.is_set():return
                part=checkpoint/f'{n:03}.zip';pending=part.with_suffix('.tmp')
                if part.exists():
                    try:
                        with zipfile.ZipFile(part) as saved:
                            assert saved.testzip() is None
                            meta=json.loads(saved.read('_checkpoint.json'))
                            assert meta['source']==m['id']
                        f.update(i,done=n+1,message=f'Reused checkpoint {n+1}')
                        continue
                    except (OSError,ValueError,KeyError,AssertionError,zipfile.BadZipFile):part.unlink(missing_ok=True)
                try:
                    with zipfile.ZipFile(pending,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
                        if stop.is_set():return
                        tick=time.perf_counter();aid=m['id'];rec=m['record'];parent=m.get('parent',rec);name=rec['name'];f.update(i,message='Analyzing '+name)
                        raw=f.object_path('variant',aid).read_bytes() if 'asset' in rec else f.source(aid)
                        if 'asset' in rec and digest(raw)!=rec['sha256']:raise ValueError('Variant checksum mismatch')
                        g=GLB(raw);out=raw;override=(livery or {}).get('request',{}).get('componentOverrides',{}).get(aid,{})
                        report=assist.inspect(g,override.get('forward'));chosen=override.get('chosen',[list(assist.key(x)) for x in report['surfaces'] if x['suggested']]);diagnostic=assist.diagnostics(g,report,chosen) if chosen else {'grade':'C','groups':[],'note':'No eligible suggested paint surfaces'}
                        serial=m.get('serial',f'{n+1:04}');vals={'aircraft':name,'serial':serial,'faction':fac.get('name','Independent'),'squadron':sq.get('name','Aircraft'),'index':str(n+1),'livery':(livery or {}).get('name','Original')};stem=f'{n+1:03}-'+safe(re.sub(r'\{(\w+)\}',lambda x:str(vals[x[1]]),p['naming']));prefix=(safe(vals['faction'])+'/'+safe(vals['squadron'])+'/'+stem+'/' if p['folders'] else '')+stem
                        meta={'name':name,'source':aid,'sourceSHA256':digest(raw),'grade':diagnostic['grade'],'diagnostics':diagnostic,'missingTextures':report['missingTextures'],'recommendedResolution':report['resolution'],'componentOverride':bool(override),'attribution':parent.get('attribution',{}),'serial':serial,'tail':m.get('tail'),'livery':vals['livery']}
                        if mode in ('assets','fleet') and livery:
                            exact=livery.get('asset')==aid;layers=copy.deepcopy(livery.get('layers',[])) if exact else []
                            r=copy.deepcopy(livery['request']);r.update(chosen=chosen,resolution=p['resolution'] or report['resolution'],tail=m.get('tail','RF'),serial=serial)
                            if not exact and (livery.get('layers') or livery.get('markingTemplates')):meta.setdefault('warnings',[]).append('Exact aircraft layers do not match this source; using portable camouflage settings instead.')
                            if not layers:
                                r.setdefault('projection','Triplanar' if r.get('zone','All')!='All' else 'UV');layers=assist.plan(g,report,r)['layers']
                            if exact:layers.extend(copy.deepcopy(livery.get('markingTemplates',[])))
                            if p['resolution']:
                                for l in layers:l['settings']['resolution']=p['resolution']
                            from .workspace import preflight
                            errors=preflight(g,layers)['errors']
                            if errors:raise ValueError('; '.join(errors))
                            for l in layers:
                                if l.get('decal'):
                                    art=l['decal'].get('art',{});art['text']=str(art.get('text','')).replace('{tail}',m.get('tail','RF')).replace('{serial}',serial)
                            def progress(stage,percent):
                                if stop.is_set():raise ValueError('Cancelled')
                                # Avoid writing the catalog for every raster checkpoint.
                                if not stage.startswith('Rasterizing'):f.update(i,message=name+': '+stage)
                            f.update(i,message='Baking '+name);out,tex,reports=bake(g,layers,decode,progress=progress)
                            validate_export(GLB(out),g);meta['bakeReports']=reports;meta['paintMaterials']=sorted({l['material'] for l in layers});styles={json.dumps({k:v for k,v in l['settings'].items() if k!='resolution'},sort_keys=True) for l in layers if not l.get('decal') and not l.get('adjustment') and l.get('enabled',True) and l.get('group_enabled',True)};meta['styleHash']=digest(json.dumps(sorted(styles)).encode())
                            if mode=='fleet':
                                identity=GLB(out);identity.doc['asset'].setdefault('extras',{})['rebelFleet']={'faction':fac['name'],'squadron':sq['name'],'tail':m['tail'],'serial':serial,'original_sha256':aid};out=encode(identity.doc,identity.binary,identity.other)
                            for k,(texture,_) in enumerate(tex):z.writestr(prefix+f'-texture-{k+1}.png',texture)
                        if stop.is_set():return
                        if mode=='scan':
                            from .release import quality_report
                            meta['qualityAssurance']=quality_report(raw)
                        if mode!='scan':
                            before=len(out)
                            if p['optimize'] and mode in ('assets','fleet'):out=optimize_glb(out)
                            validate_export(GLB(out));from .release import quality_report;meta['qualityAssurance']=quality_report(out);meta['bytesBeforeOptimization']=before;meta['bytes']=len(out);meta['sha256']=digest(out)
                            renderer=Preview(GLB(out));forward=report['forward'];thumb=renderer.render('three-quarter',320,forward,'transparent');z.writestr(prefix+'-thumbnail.png',png(thumb))
                            if mode=='thumbs':atomic(f.root/'thumbs'/(aid+'.png'),png(thumb))
                            else:
                                if p['includeGLB']:meta['file']=prefix+'.glb';z.writestr(meta['file'],out)
                                for angle in p['angles']:
                                    if stop.is_set():return
                                    z.writestr(prefix+'-'+angle+'.png',png(renderer.render(angle,p['size'],forward,p['environment'])))
                                z.writestr(prefix+'-profile.png',png(renderer.render('left',p['size'],forward,'transparent')))
                        meta['seconds']=round(time.perf_counter()-tick,4);z.writestr('_checkpoint.json',json.dumps(meta))
                    if stop.is_set():return
                    os.replace(pending,part)
                    f.update(i,done=n+1,message=f'{n+1}/{len(req["members"])} complete')
                finally:pending.unlink(missing_ok=True)
            with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
                for n in range(len(req['members'])):
                    if stop.is_set():return
                    with zipfile.ZipFile(checkpoint/f'{n:03}.zip') as part:
                        meta=json.loads(part.read('_checkpoint.json'));manifest.append(meta)
                        for filename in part.namelist():
                            if filename=='_checkpoint.json':continue
                            data=part.read(filename);z.writestr(filename,data)
                            if filename.endswith('-thumbnail.png'):
                                with Image.open(io.BytesIO(data)) as im:entries.append((meta['name'],im.copy(),f"Grade {meta['grade']} | {meta['serial']}"))
                if entries:z.writestr('catalog.png',png(contact(entries,p['columns'])))
                consistency={'duplicateSerials':len({m['serial'] for m in manifest})!=len(manifest),'styleHashes':sorted({m['styleHash'] for m in manifest if 'styleHash' in m}),'styleConsistent':len({m['styleHash'] for m in manifest if 'styleHash' in m})<=1,'reviewRequired':[m['name'] for m in manifest if m['grade']!='A' or m.get('warnings') or not m.get('qualityAssurance',{}).get('valid',True)]}
                z.writestr('manifest.json',json.dumps({'version':1,'mode':mode,'profile':p,'aircraft':manifest,'consistency':consistency},indent=2))
                f.update(i,benchmark={'totalSeconds':round(sum(m['seconds'] for m in manifest),3),'aircraft':len(manifest),'meanSeconds':round(sum(m['seconds'] for m in manifest)/max(1,len(manifest)),3),'grades':{grade:sum(m['grade']==grade for m in manifest) for grade in ('A','B','C')},'bytesSaved':sum(m.get('bytesBeforeOptimization',0)-m.get('bytes',0) for m in manifest)})
        if not stop.is_set():
            os.replace(tmp,f.root/'exports'/(i+'.zip'))
            import shutil
            shutil.rmtree(checkpoint,ignore_errors=True)
    finally:tmp.unlink(missing_ok=True)
