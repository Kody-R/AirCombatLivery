"""Bounded decorative artwork library and source-space placement for mobile."""
import base64, copy, hashlib, io, json, math, re
import numpy as np
from PIL import Image
from livery.advanced import Scene
from livery.engine import settings, png
from livery.markings import INSIGNIA, artwork, color
from livery.fleet import ANCHORS, place_anchor, atomic
from livery.assist import select

MiB=1024**2
WEAR_KEYS=('fade','grime','scratches','chips','panel','stain')
WEAR_PRESETS={'Factory fresh':[0,0,0,0,0,0], 'Light service':[20,15,8,5,20,8], 'Operational wear':[40,35,20,18,35,25], 'Heavy service':[65,60,45,40,60,45], 'Desert dust':[55,75,12,15,25,10], 'Maritime wear':[40,50,25,25,40,30]}
CATEGORIES={k:('Factions & emblems' if k.endswith(('crest','shield','emblem')) else 'Nose art' if k in ('Shark mouth','Tiger teeth') else 'Identity & stencils' if k in ('Tail code','Serial number','Custom text','Rescue arrow','Danger intake','Ejection seat','No step','Fuel','Ground here') else 'National insignia') for k in INSIGNIA}

def number(v,lo,hi):
    v=float(v)
    if not math.isfinite(v) or not lo<=v<=hi:raise ValueError('Value outside allowed range')
    return v

def art_spec(q):
    kind=q.get('kind','Custom text')
    if kind not in INSIGNIA:raise ValueError('Unknown marking')
    s={'kind':kind,'text':str(q.get('text',''))[:48],'fg':color(q.get('fg','#e4e6e4')),'bg':color(q.get('bg','#35485c')),'accent':color(q.get('accent','#a44b45')),'low':bool(q.get('low',False)),'shape':q.get('shape','Shield'),'symbol':q.get('symbol','Star'),'motto':str(q.get('motto',''))[:48]}
    if s['shape'] not in ('Shield','Roundel','Diamond') or s['symbol'] not in ('Star','Compass','Wings','Lightning','Chevron'):raise ValueError('Invalid emblem')
    return s

def png_art(raw):
    if not 0<len(raw)<=4*MiB:raise ValueError('PNG upload limit is 4 MiB')
    with Image.open(io.BytesIO(raw)) as im:
        if im.format!='PNG' or max(im.size)>1024 or min(im.size)<1:raise ValueError('Use a PNG no larger than 1024 × 1024')
        im=im.convert('RGBA');b=io.BytesIO();im.save(b,format='PNG');data=b.getvalue()
        if len(data)>4*MiB:raise ValueError('Decoded PNG exceeds artwork budget')
        if not im.getchannel('A').getbbox():raise ValueError('Artwork is fully transparent')
        return data

class ArtworkLibrary:
    def __init__(self,root):self.root=root/'artwork';self.root.mkdir(exist_ok=True);self.path=self.root/'index.json'
    def read(self):
        try:return json.loads(self.path.read_text())
        except (OSError,ValueError):return {'items':[],'favorites':[],'packages':[]}
    def image(self,id):
        if not re.fullmatch('[0-9a-f]{64}',id):raise ValueError('Invalid artwork ID')
        return (self.root/(id+'.png')).read_bytes()
    def upload(self,raw,name):
        data=png_art(raw);id=hashlib.sha256(data).hexdigest();d=self.read()
        if not any(x['id']==id for x in d['items']):
            if len(d['items'])>=40 or sum(f.stat().st_size for f in self.root.glob('*.png'))+len(data)>24*MiB:raise ValueError('Artwork library full; delete unused artwork')
            atomic(self.root/(id+'.png'),data);d['items'].append({'id':id,'name':str(name)[:80]})
            atomic(self.path,json.dumps(d).encode())
        return {'id':id,'library':d}
    def spec(self,q):
        if q.get('artwork'):
            id=q['artwork'];self.image(id);return {'artwork':id}
        return {'art':art_spec(q.get('art',{}))}
    def change(self,q):
        d=self.read();action=q['action']
        if action=='favorite':
            id=q['id'];valid=set(INSIGNIA)|{x['id'] for x in d['items']}
            if id not in valid:raise ValueError('Unknown favorite')
            if id in d['favorites']:d['favorites'].remove(id)
            else:d['favorites'].append(id)
        elif action=='delete':
            id=q['id'];self.image(id)
            d['items']=[x for x in d['items'] if x['id']!=id];d['favorites']=[x for x in d['favorites'] if x!=id];d['packages']=[x for x in d['packages'] if not any(e.get('artwork')==id for e in x['entries'])];(self.root/(id+'.png')).unlink()
        elif action=='package-save':
            name=str(q['name']).strip()[:80];entries=q['entries']
            if not name or not isinstance(entries,list) or not 1<=len(entries)<=8:raise ValueError('Package needs a name and 1–8 markings')
            entries=[{**self.spec(e),**decal_options(e),'anchor':anchor(e['anchor'])} for e in entries]
            d['packages']=[{'name':name,'entries':entries}]+[x for x in d['packages'] if x['name']!=name];d['packages']=d['packages'][:24]
        elif action=='package-delete':d['packages']=[x for x in d['packages'] if x['name']!=q['name']]
        else:raise ValueError('Unknown artwork library action')
        atomic(self.path,json.dumps(d,allow_nan=False).encode());return d

def anchor(name):
    if name not in ANCHORS:raise ValueError('Unknown placement anchor')
    return name

def decal_options(q):
    return {'width':number(q.get('width',.12),.005,.5),'rotation':number(q.get('rotation',0),-360,360),'depth':number(q.get('depth',.025),.005,.08),'opacity':number(q.get('opacity',100),0,100),'mirror':bool(q.get('mirror',False))}

def nearest(scene,origin,direction):
    """First actual triangle, including protected and transparent components."""
    o=np.asarray(origin,dtype=float);v=np.asarray(direction,dtype=float)
    if o.shape!=(3,) or v.shape!=(3,) or not np.isfinite(o).all() or not np.isfinite(v).all() or np.linalg.norm(v)<1e-9:raise ValueError('Invalid placement ray')
    v/=np.linalg.norm(v);best=np.inf;hit=None
    for mi,p,pos,ids in scene.parts:
        for start in range(0,len(ids),16384):
            a,b,c=pos[ids[start:start+16384]].transpose(1,0,2);e=b-a;f=c-a;h=np.cross(v,f);det=np.einsum('ij,ij->i',e,h);valid=np.abs(det)>1e-12;inv=np.divide(1,det,out=np.zeros_like(det),where=valid);q=o-a;u=np.einsum('ij,ij->i',q,h)*inv;r=np.cross(q,e);w=r@v*inv;t=np.einsum('ij,ij->i',f,r)*inv;ok=valid&(u>=0)&(w>=0)&(u+w<=1)&(t>0)&(t<best)
            if ok.any():
                i=int(np.argmin(np.where(ok,t,np.inf)));best=float(t[i]);n=np.cross(e[i],f[i]);n/=max(np.linalg.norm(n),1e-12)
                # Preserve original triangle winding for the UV projection.
                hit={'material':p.get('material'),'mesh':mi,'point':scene.normalized(o+v*best).tolist(),'normal':n.tolist()}
    return hit

def tangent(n,right):
    n=np.asarray(n);r=np.asarray(right,dtype=float)
    if r.shape!=(3,) or not np.isfinite(r).all():raise ValueError('Invalid decal tangent')
    r=r-n*np.dot(r,n)
    if np.linalg.norm(r)<1e-6:r=np.cross(n,[0,1,0])
    if np.linalg.norm(r)<1e-6:r=np.cross(n,[1,0,0])
    return (r/np.linalg.norm(r)).tolist()

def placement(scene,report,q):
    groups=select(report,q['chosen']);forward=q.get('forward',report['forward'])
    if forward not in ('+X','-X','+Z','-Z'):raise ValueError('Invalid orientation')
    if q.get('anchor'):
        name=anchor(q['anchor']);hits=[]
        for mat,meshes in groups.items():
            try:
                h=place_anchor(scene,mat,meshes,forward,name);point=np.array(h['point']);n=np.array(h['normal']);actual=nearest(scene,scene.center+(point+n*.06)*scene.unit,-n)
                if actual and actual['material']==mat and actual['mesh'] in meshes and np.linalg.norm(np.array(actual['point'])-point)<.015:hits.append({**actual,'right':tangent(actual['normal'],h['right'])})
            except ValueError:continue
        if not hits:raise ValueError('No safe anchor found. Tap a visible paintable surface instead.')
        hit=hits[0]
    else:
        hit=nearest(scene,q['origin'],q['direction'])
        if not hit or hit['mesh'] not in groups.get(hit['material'],[]):raise ValueError('Tap hit no selected paintable surface (protected or excluded).')
        hit['right']=tangent(hit['normal'],q.get('right',[1,0,0]))
    return hit

def decal_layers(g,report,q,library,resolution):
    scene=Scene(g);hit=placement(scene,report,q);opts=decal_options(q);forward=q.get('forward',report['forward']);spec=library.spec(q);art=spec.get('art');data=None
    if 'artwork' in spec:data='data:image/png;base64,'+base64.b64encode(library.image(spec['artwork'])).decode()
    # Use a second verified hit instead of projecting blindly on a mirrored protected part.
    hits=[hit]
    if opts.pop('mirror'):
        reflect=np.ones(3);reflect[2 if forward.endswith('X') else 0]=-1;p=np.array(hit['point'])*reflect;n=np.array(hit['normal'])*reflect
        other=nearest(scene,scene.center+(p+n*.08)*scene.unit,-n);groups=select(report,q['chosen'])
        if not other or other['mesh'] not in groups.get(other['material'],[]) or np.linalg.norm(np.array(other['point'])-p)>.04:raise ValueError('Mirrored position does not hit a selected safe surface')
        other['right']=tangent(other['normal'],-np.array(hit['right'])*reflect)
        if np.linalg.norm(np.array(other['point'])-np.array(hit['point']))>.005:hits.append(other)
    out=[]
    for h in hits:
        d={k:h[k] for k in ('point','normal','right')};d.update(opts,mirror=False)
        if data:d['image']=data
        else:d['art']=art
        out.append({'name':art['kind'] if art else 'Custom PNG decal','enabled':True,'material':h['material'],'meshes':[h['mesh']],'settings':settings({'resolution':resolution,'finish':'Original'}),'mode':'Top','zone':'All','forward':forward,'strokes':[],'decal':d})
    return out

def wear_values(q):return {k:number(q.get(k,0),0,100) for k in WEAR_KEYS}

def wear_layers(report,q,resolution):
    values=wear_values(q['wear']);opacity=number(q.get('opacity',100),0,100);seed=int(number(q.get('seed',42),0,4294967295));groups=select(report,q['chosen'])
    return [{'name':str(q.get('name','Weathering'))[:80],'enabled':True,'material':m,'meshes':ids,'mode':'UV','zone':'All','forward':report['forward'],'strokes':[],'settings':settings({'resolution':resolution,'finish':'Original','opacity':opacity,'seed':seed}),'wear':values,'wearOnly':True} for m,ids in groups.items()]
