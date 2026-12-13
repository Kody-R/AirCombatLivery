"""Persistent content-addressed originals, fleet records and cooperative background jobs."""
import copy, hashlib, io, json, os, re, threading, time, uuid, zipfile
import numpy as np
from pathlib import Path
from PIL import Image
from .engine import GLB, png, encode
from .advanced import Scene,bake,orient
from .rendering import Preview,sheet,VIEWS
from .repack import repack
from .charts import chart_repack
from .catalog import SIGNATURES

def digest(b):return hashlib.sha256(b).hexdigest()
def uid():return uuid.uuid4().hex
def safe(s):return re.sub(r'[^a-zA-Z0-9_-]+','-',str(s)).strip('-')[:80] or 'aircraft'
def atomic(path,data):
    tmp=path.with_name(path.name+'.'+uid()+'.tmp');tmp.write_bytes(data);os.replace(tmp,path)
def read_json(p,default):
    if not p.exists():return copy.deepcopy(default)
    return json.loads(p.read_text('utf-8'))
def decode(value):
    if not value:return None
    import base64
    b=base64.b64decode(value.split(',',1)[-1],validate=True)
    if len(b)>32*1024*1024:raise ValueError('Image too large')
    with Image.open(io.BytesIO(b)) as im:
        if max(im.size)>8192:raise ValueError('Image too large')
        return im.copy()

class Fleet:
    def __init__(self,root=None):
        self.root=Path(root or os.environ.get('REBEL_FLEET_PATH',Path.home()/'.rebel_livery_studio'/'fleet'));self.root.mkdir(parents=True,exist_ok=True)
        for n in ('originals','variants','thumbs','exports','cache'): (self.root/n).mkdir(exist_ok=True)
        self.lock=threading.RLock();self.path=self.root/'catalog.json';self.db=read_json(self.path,{'version':1,'assets':{},'variants':{},'factions':{},'squadrons':{},'templates':{},'zones':{},'jobs':{}});self.events={};self.worker=None
        for j in self.db['jobs'].values():
            if j['state'] in ('queued','running','cancelling'):j['state']='interrupted';j['error']='Application closed; resume saved aircraft checkpoints.'
        self.save()
    def save(self):atomic(self.path,json.dumps(self.db,ensure_ascii=False,indent=2).encode())
    def snapshot(self):
        with self.lock:return copy.deepcopy(self.db)
    def object_path(self,kind,id):
        if not re.fullmatch('[a-f0-9]{32,64}',id):raise ValueError('Invalid identifier')
        folder,ext={'asset':('originals','.glb'),'variant':('variants','.glb'),'thumb':('thumbs','.png'),'job':('exports','.zip')}[kind];p=self.root/folder/(id+ext)
        if not p.is_file():raise ValueError('Asset not found')
        return p
    def source(self,id):
        with self.lock:
            if id not in self.db['assets']:raise ValueError('Unknown aircraft')
        b=self.object_path('asset',id).read_bytes()
        if digest(b)!=id:raise ValueError('Original checksum mismatch')
        return b
    def import_asset(self,data,name,category='Unclassified',tags=None):
        g=GLB(data);scene=Scene(g);h=digest(data);info=g.info();name=str(name)[:160];forward='+X' if 'F-22' in str(info['asset'].get('extras',{})) else '+Z';rec={'id':h,'name':name,'category':str(category)[:80],'tags':[str(t)[:64] for t in (tags or [])][:30],'bytes':len(data),'meshes':info['meshCount'],'materials':info['materials'],'images':info['images'],'triangles':sum(len(p[3]) for p in scene.parts),'dimensions':scene.span.tolist(),'attribution':info['asset'],'forward':forward}
        with self.lock:
            if h in self.db['assets']:return copy.deepcopy(self.db['assets'][h])
            p=self.root/'originals'/(h+'.glb');atomic(p,data);self.db['assets'][h]=rec;self.save()
        try:atomic(self.root/'thumbs'/(h+'.png'),png(Preview(g).render(size=320,forward=forward)))
        except Exception as e:
            with self.lock:self.db['assets'][h]['thumbnail_error']=str(e);self.save()
        return rec
    def put(self,kind,rec):
        if kind not in ('assets','factions','squadrons','templates','zones'):raise ValueError('Invalid collection')
        with self.lock:
            r=copy.deepcopy(rec);i=r.get('id') or uid();r['id']=i
            if kind=='assets':
                old=self.db[kind].get(i)
                if not old:raise ValueError('Unknown aircraft')
                r={**old,**{k:r[k] for k in ('name','category','tags','forward','notes') if k in r}}
                if not isinstance(r['tags'],list) or not all(isinstance(t,str) for t in r['tags']) or not isinstance(r['name'],str) or not isinstance(r['category'],str):raise ValueError('Invalid aircraft metadata')
                if r['forward'] not in ('+X','-X','+Z','-Z'):raise ValueError('Invalid forward axis')
            else:
                if not re.fullmatch('[a-f0-9]{32}',i):raise ValueError('Invalid record ID')
                if not isinstance(r.get('name'),str) or not r['name'].strip() or len(r['name'])>160:raise ValueError('Name required (1–160 characters)')
                for key in ('decals','layers'):
                    if key in r and (not isinstance(r[key],list) or len(r[key])>32 or not all(isinstance(x,dict) for x in r[key])):raise ValueError('Invalid '+key+' array')
                if 'camouflage' in r and not isinstance(r['camouflage'],dict):raise ValueError('Invalid camouflage settings')
                if kind=='squadrons':
                    if r.get('faction') not in self.db['factions']:raise ValueError('Select a faction')
                    roster=r.get('roster',[]);
                    if not isinstance(roster,list) or len(roster)>100 or not all(isinstance(x,dict) for x in roster):raise ValueError('Roster limit: 100 aircraft')
                    seen=set();serials=set();tail=str(r.get('tail','RF'))[:12];prefix=str(r.get('serialPrefix','26-'))[:20];nextnum=max(1,int(r.get('nextSerial',1)))
                    for m in roster:
                        if m.get('asset') not in self.db['assets']:raise ValueError('Unknown roster aircraft')
                        m['id']=m.get('id') or uid()
                        if m['id'] in seen:raise ValueError('Duplicate roster ID')
                        seen.add(m['id']);m['tail']=m.get('tail') or tail
                        if m.get('serial') and m['serial'] in serials:raise ValueError('Duplicate serial')
                        if m.get('serial'):serials.add(m['serial'])
                    for m in roster:
                        if not m.get('serial'):
                            while f'{prefix}{nextnum:04d}' in serials:nextnum+=1
                            m['serial']=f'{prefix}{nextnum:04d}';serials.add(m['serial']);nextnum+=1
                    r['nextSerial']=nextnum;r['roster']=roster
            self.db[kind][i]=r;self.save();return copy.deepcopy(r)
    def save_variant(self,asset,data,name,settings=None):
        self.source(asset);g=GLB(data);i=uid();r={'id':i,'asset':asset,'name':str(name)[:160],'sha256':digest(data),'bytes':len(data),'settings':settings or {},'created':time.time()};atomic(self.root/'variants'/(i+'.glb'),data)
        try:atomic(self.root/'thumbs'/(i+'.png'),png(Preview(g).render(size=320,forward=self.db['assets'][asset]['forward'])))
        except Exception as e:r['thumbnail_error']=str(e)
        with self.lock:self.db['variants'][i]=r;self.save()
        return r
    def delete_variant(self,i):
        with self.lock:
            if i not in self.db['variants']:raise ValueError('Unknown variant')
            del self.db['variants'][i];self.save()
            for p in (self.root/'variants'/(i+'.glb'),self.root/'thumbs'/(i+'.png')):p.unlink(missing_ok=True)
    def recover(self,request=None):
        p=self.root/'recovery.json'
        with self.lock:
            if request is not None:atomic(p,json.dumps(request).encode());return {'saved':True}
            return read_json(p,None)
    def submit(self,request):
        req=copy.deepcopy(request);kind=req.get('kind','fleet');req['kind']=kind;snap=self.snapshot()
        if kind=='fleet':
            squad=snap['squadrons'].get(req.get('squadron'))
            if not squad or not squad.get('roster'):raise ValueError('Select a nonempty squadron')
            req['squadronRecord']=squad;req['factionRecord']=snap['factions'][squad['faction']];req['templates']=snap['templates'];req['zones']=snap['zones'];req['members']=squad['roster'];total=len(req['members'])
        elif kind=='renders':
            req['members']=req.get('members',[]);total=len(req['members']);
            if not all(m.get('id') in snap['assets'] or m.get('id') in snap['variants'] for m in req['members']):raise ValueError('Unknown render asset')
        elif kind=='production':
            total=len(req['members'])
        else:raise ValueError('Unknown job kind')
        if not 1<=total<=100:raise ValueError('Jobs support 1–100 aircraft')
        i=uid();j={'id':i,'kind':kind,'state':'queued','done':0,'total':total,'created':time.time(),'request':req,'message':'Queued'}
        with self.lock:
            self.db['jobs'][i]=j;self.events[i]=threading.Event();self.save()
            if self.worker is None or not self.worker.is_alive():self.worker=threading.Thread(target=self._work,daemon=True);self.worker.start()
        return copy.deepcopy(j)
    def resume(self,i):
        with self.lock:
            j=self.db['jobs'].get(i)
            if not j or j['kind']!='production' or j['state'] not in ('interrupted','failed','cancelled'):raise ValueError('Choose an interrupted production job')
            j.update(state='queued',message='Resuming saved checkpoints',error=None)
            self.events[i]=threading.Event();self.save()
            if self.worker is None or not self.worker.is_alive():self.worker=threading.Thread(target=self._work,daemon=True);self.worker.start()
            return copy.deepcopy(j)
    def update(self,i,**kw):
        with self.lock:self.db['jobs'][i].update(kw);self.save()
    def cancel(self,i):
        with self.lock:
            j=self.db['jobs'].get(i)
            if not j:raise ValueError('Unknown job')
            if j['state'] in ('queued','running','cancelling'):
                self.events[i].set();j['state']='cancelled' if j['state']=='queued' else 'cancelling';self.save()
            return copy.deepcopy(j)
    def _work(self):
        while True:
            with self.lock:
                j=next((x for x in self.db['jobs'].values() if x['state']=='queued'),None)
                if not j:self.worker=None;return
                i=j['id'];self.update(i,state='running',message='Starting')
            try:self._run(i,j['request'],self.events[i]);self.update(i,state='cancelled' if self.events[i].is_set() else 'completed',message='Cancelled' if self.events[i].is_set() else 'Export ready')
            except Exception as e:self.update(i,state='cancelled' if self.events[i].is_set() else 'failed',error='' if self.events[i].is_set() else str(e),message='Cancelled' if self.events[i].is_set() else 'Failed')
    def _run(self,i,req,stop):
        if req['kind']=='production':
            from .production import run_job
            return run_job(self,i,req,stop)
        tmp=self.root/'exports'/(i+'.tmp');entries=[];manifest=[];kind=req['kind'] if 'kind' in req else 'fleet'
        try:
            with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
                for n,m in enumerate(req['members']):
                    if stop.is_set():return
                    if kind=='fleet':
                        aid=m['asset'];rec=self.db['assets'][aid];data=self.source(aid);layers,options=build_layers(GLB(data),rec,m,req);g=GLB(data)
                        if options.get('repack'):
                            targets={(l['material'],tuple(l['meshes'])) for l in layers}
                            if len(targets)!=1:raise ValueError('Automatic repack requires one target group')
                            mat,meshes=next(iter(targets));out,report=chart_repack(g,mat,meshes,int(options.get('resolution',2048)));g=GLB(out)
                            for l in layers:l['material']=report['material']
                        key=digest(aid.encode()+json.dumps({'layers':layers,'options':options,'engine':'0.5.0-coverage'},sort_keys=True).encode());cache=self.root/'cache'/(key+'.zip');self.update(i,message='Baking '+rec['name'])
                        if cache.exists():
                            with zipfile.ZipFile(cache) as c:out=c.read('model.glb');tex=[c.read(k) for k in sorted(c.namelist()) if k.endswith('.png')];reports=json.loads(c.read('reports.json'))
                        else:
                            out,pr,reports=bake(g,layers,decode,Scene(g));tex=[t for t,_ in pr];buf=io.BytesIO()
                            with zipfile.ZipFile(buf,'w',zipfile.ZIP_STORED) as c:
                                c.writestr('model.glb',out);c.writestr('reports.json',json.dumps(reports))
                                for k,t in enumerate(tex):c.writestr(f'{k:02}.png',t)
                            atomic(cache,buf.getvalue());self.trim_cache()
                        if stop.is_set():return
                        identity=GLB(out);identity.doc['asset'].setdefault('extras',{})['rebelFleet']={'faction':req['factionRecord']['name'],'squadron':req['squadronRecord']['name'],'tail':m['tail'],'serial':m['serial'],'original_sha256':aid};out=encode(identity.doc,identity.binary,identity.other)
                        name=f'{rec["name"]} {m["serial"]}';stem=f'{n+1:03}-{safe(name)}';z.writestr(stem+'.glb',out)
                        for k,t in enumerate(tex):z.writestr(f'{stem}-texture-{k+1}.png',t)
                        g=GLB(out);meta={'asset':aid,'tail':m['tail'],'serial':m['serial'],'reports':reports,'settings':layers,'warnings':[f"Decal {d['kind']} ({d['text']}) has only {d['painted_texels']} covered texels; inspect placement and resolution" for r in reports for d in r.get('decals',[]) if d['painted_texels']<100],'file':stem+'.glb','sha256':digest(out)}
                    else:
                        aid=m['id'];isvariant=aid in self.db['variants'];r=self.db['variants'][aid] if isvariant else self.db['assets'][aid];rec=self.db['assets'][r['asset']] if isvariant else r;out=self.object_path('variant',aid).read_bytes() if isvariant else self.source(aid);g=GLB(out);
                        if isvariant and digest(out)!=r['sha256']:raise ValueError('Variant checksum mismatch')
                        name=r['name'];stem=f'{n+1:03}-{safe(name)}';meta={'asset':aid,'sha256':digest(out)}
                        if req.get('includeGLB',True):z.writestr(stem+'.glb',out);meta['file']=stem+'.glb'
                    if stop.is_set():return
                    self.update(i,message=f'Rendering {n+1}/{len(req["members"])}: {name}');renderer=Preview(g);forward=rec.get('forward','+Z');thumb=renderer.render(size=320,forward=forward);z.writestr(stem+'-thumbnail.png',png(thumb));detail=f'{rec["triangles"]:,} triangles | {rec["category"]}';entries.append((name,thumb,detail));meta.update(name=name,attribution=rec['attribution'],triangles=rec['triangles'],dimensions=rec['dimensions']);manifest.append(meta)
                    angles=req.get('angles',[]);frames=int(req.get('turntable',0));size=int(req.get('size',640));environment=req.get('environment','studio');photo=decode(req.get('photo'))
                    if not 0<=frames<=36 or len(angles)>7:raise ValueError('Too many views')
                    for ai,a in enumerate(angles):
                        if stop.is_set():return
                        self.update(i,message=f'{name}: view {ai+1}/{len(angles)}')
                        z.writestr(f'{stem}-{safe(a)}.png',png(renderer.render(a,size,forward,environment,photo)))
                    for f in range(frames):
                        if stop.is_set():return
                        self.update(i,message=f'{name}: turntable {f+1}/{frames}')
                        z.writestr(f'{stem}-turntable/{f:03}.png',png(renderer.render((f*360/frames,20),size,forward,environment,photo)))
                    z.writestr(stem+'-card.png',png(sheet([(name,thumb,detail)],'Aircraft specification')));self.update(i,done=n+1,message=f'{n+1}/{len(req["members"])} aircraft complete')
                if stop.is_set():return
                z.writestr('manifest.json',json.dumps({'version':1,'kind':kind,'aircraft':manifest},indent=2));z.writestr('contact-sheet.png',png(sheet(entries)))
            if not stop.is_set():os.replace(tmp,self.root/'exports'/(i+'.zip'))
        finally:tmp.unlink(missing_ok=True)
    def trim_cache(self):
        files=sorted((self.root/'cache').glob('*.zip'),key=lambda p:p.stat().st_mtime);total=sum(p.stat().st_size for p in files)
        for p in files:
            if total<=512*1024*1024:break
            total-=p.stat().st_size;p.unlink(missing_ok=True)

ANCHORS={
    'upper-left-wing':(-.72,.0,.0,'top'), 'upper-right-wing':(.72,.0,.0,'top'),
    'nose-left':(-1,.0,.58,'side'), 'nose-right':(1,.0,.58,'side'),
    'tail-left':(-1,.65,-.73,'side'), 'tail-right':(1,.65,-.73,'side'),
    'rear-left':(-1,.20,-.45,'side'), 'rear-right':(1,.20,-.45,'side'),
}
def place_anchor(scene,mat,meshes,forward,name):
    if name not in ANCHORS:raise ValueError('Unknown decal anchor: '+str(name))
    # Coordinates are proportional to selected airframe bounds; rays find actual geometry.
    candidates=[orient(scene.normalized(pos),{'forward':forward}) for mi,p,pos,_ in scene.parts if mi in meshes and p.get('material')==mat]
    if not candidates:raise ValueError('No selected geometry for anchor')
    lo=np.min([p.min(0) for p in candidates],axis=0);hi=np.max([p.max(0) for p in candidates],axis=0);center=(lo+hi)/2;half=(hi-lo)/2
    x,y,z,kind=ANCHORS[name]
    def inverse(v):
        a,b,c=v
        return np.array({'+Z':(a,b,c),'-Z':(-a,b,-c),'+X':(c,b,-a),'-X':(-c,b,a)}[forward])
    for dz,dy in [(0,0),(.10,0),(-.10,0),(0,-.2),(0,-.4),(.2,-.3),(-.2,-.3)]:
        origin=center+half*np.array([x,np.clip(y+dy,-.9,.9),np.clip(z+dz,-.9,.9)])
        if kind=='top':origin[1]=hi[1]+1;direction=np.array([0,-1,0]);preferred=np.array([1,0,0])
        else:origin[0]=(hi[0]+1) if x>0 else (lo[0]-1);direction=np.array([-np.sign(x),0,0]);preferred=np.array([0,0,1 if x>0 else -1])
        hit=scene.pick(scene.center+inverse(origin)*scene.unit,inverse(direction),mat,meshes,True)
        if hit:
            n=np.array(hit['normal']);r=inverse(preferred);r=r-n*np.dot(r,n)
            if np.linalg.norm(r)<1e-6:r=np.cross(n,[0,1,0])
            if np.linalg.norm(r)<1e-6:r=np.cross(n,[1,0,0])
            return {**hit,'right':(r/np.linalg.norm(r)).tolist()}
    raise ValueError(f'No selected surface hit for anchor {name}; place manually in the studio')

def build_layers(g,rec,m,req):
    squad=req['squadronRecord'];faction=req['factionRecord'];template=req['templates'].get(m.get('template') or squad.get('template'),{});zone=req['zones'].get(m.get('zone') or squad.get('zone'),{});target={**template.get('target',{}),**zone.get('target',{}),**m.get('target',{})};mat=target.get('material');meshes=target.get('meshes');forward=target.get('forward',rec['forward'])
    if mat is None or not meshes:raise ValueError(f'{rec["name"]}: explicitly select airframe material and mesh IDs in a paint-zone profile or roster override')
    base={**faction.get('camouflage',{}),**squad.get('camouflage',{}),**template.get('camouflage',{})};res=int(template.get('resolution',base.get('resolution',1024)));base['resolution']=res
    if not base.get('colors'):base={**SIGNATURES['Ghost Protocol']['settings'],**base};base['colors']=faction.get('colors') or base['colors']
    common={'material':int(mat),'meshes':meshes,'forward':forward,'enabled':True,'mode':'Triplanar','zone':'All','settings':base,'strokes':[]}
    layers=[{**common,**l,'material':int(mat),'meshes':meshes,'forward':forward,'settings':{**base,**l.get('settings',{})}} for l in (template.get('layers') or zone.get('layers') or [{}])]
    # Explicit normalized-space placements saved per aircraft/zone. Text substitutions use roster identity.
    specs=[*faction.get('decals',[]),*squad.get('decals',[]),*template.get('decals',[]),*zone.get('decals',[])]
    if squad.get('autoIdentity'):
        specs.extend([{'art':{'kind':'Tail code','text':'{tail}','low':True,'fg':'#555d65'},'anchor':'tail-left','mirror':True,'width':.14,'depth':.035},{'art':{'kind':'Serial number','text':'{serial}','low':True,'fg':'#555d65'},'anchor':'rear-left','mirror':True,'width':.23,'depth':.04}])
    scene=None
    for spec in specs:
        d=copy.deepcopy(spec);
        if d.get('anchor'):
            if scene is None:scene=Scene(g)
            d.update(place_anchor(scene,int(mat),meshes,forward,d['anchor']))
        d['art']={**d.get('art',{})};d['art']['text']=str(d['art'].get('text','')).replace('{tail}',m['tail']).replace('{serial}',m['serial']).replace('{squadron}',squad['name']).replace('{faction}',faction['name']);layers.append({**common,'mode':'UV','settings':{**base,'finish':'Original'},'decal':d})
    if len(layers)>32:raise ValueError('Template exceeds 32 layers')
    return layers,{'repack':bool(template.get('repack',False)),'resolution':res}
