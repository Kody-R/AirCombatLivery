"""Persistent local workspace and conservative GLB preflight helpers."""
import os, json, hashlib, copy, threading, time, re, uuid, base64, io
from PIL import Image
from pathlib import Path
from .engine import GLB
from .advanced import Scene
from .graphics import components
from .fleet import atomic

PROTECTED={'Cockpit/glass','Landing gear','Exhaust/engine'}
DEFAULT_PREFS={'mode':'Simple','autoPreview':True,'sidebar':True,'tutorial':False,'shortcuts':{}}

def analyze(g):
    info=g.info(); comps=components(g); span=None
    try: span=Scene(g).span.tolist()
    except (ValueError,KeyError,IndexError,TypeError): pass
    # Shape gives an axis only; the sign cannot reliably be inferred from bounds.
    axis='+X' if span and span[0]>span[2]*1.08 else '+Z'
    if 'F-22 Raptor' in str(info.get('asset',{})):axis='+X'
    suggestions=[]
    for m in info['materials']:
        p=g.doc['materials'][m['index']].get('pbrMetallicRoughness',{}).get('baseColorTexture',{})
        uv='TEXCOORD_'+str(p.get('extensions',{}).get('KHR_texture_transform',{}).get('texCoord',p.get('texCoord',0)))
        for mesh in m['meshes']:
            mid=mesh['mesh']; matching=[c for c in comps if c['mesh']==mid and c['material']==m['index']]; name=mesh['name'];cats={c['category'] for c in matching}
            prims=[p for p in g.doc['meshes'][mid]['primitives'] if p.get('material')==m['index']]
            eligible=bool(prims) and all(uv in p.get('attributes',{}) for p in prims) and not m.get('error')
            protected=bool(cats&PROTECTED) or m['alpha']!='OPAQUE' or bool(re.search(r'cockpit|canopy|glass|hud|landing|wheel|tire|exhaust|nozzle|light|gear',name,re.I))
            known=bool(cats&{'Airframe','Wing','Tail'}) or bool(re.search(r'airframe|fuselage|wing|body|tail',name,re.I))
            suggestions.append({'material':m['index'],'mesh':mid,'name':name,'eligible':eligible,'protected':protected,'suggested':eligible and not protected and known,'category':', '.join(sorted(cats)) or 'Unclassified'})
    sizes=[max(m['size']) for m in info['materials'] if m['size']]
    return {'forward':axis,'orientationNote':'Estimated longitudinal axis; verify nose direction and sign.','span':span,'resolution':2048 if max(sizes or [1024])>=1024 else 1024,'surfaces':suggestions}

def preflight(g,layers,resolution=0):
    errors=[];warnings=[];groups=set();memory=0;d=g.doc;info=None
    if resolution not in (0,512,1024,2048,4096,8192):errors.append('Choose a supported texture resolution.')
    if not isinstance(layers,list) or not 1<=len(layers)<=32:return {'errors':['Project needs 1–32 layers.'],'warnings':[],'estimatedRGBABytes':0,'groups':0}
    for l in layers:
        if not l.get('enabled',True) or not l.get('group_enabled',True):continue
        mat=l.get('material'); meshes=l.get('meshes',[]);r=resolution or l.get('settings',{}).get('resolution',0)
        if not isinstance(mat,int) or not 0<=mat<len(d.get('materials',[])) or not meshes or not set(meshes)<={u['mesh'] for u in g.usages(mat)}:errors.append('Select valid paintable meshes for '+str(l.get('name','layer')));continue
        m=d['materials'][mat];p=m.get('pbrMetallicRoughness',{}).get('baseColorTexture',{});uv='TEXCOORD_'+str(p.get('extensions',{}).get('KHR_texture_transform',{}).get('texCoord',p.get('texCoord',0)))
        if any(uv not in q.get('attributes',{}) for mi in meshes for q in d['meshes'][mi]['primitives'] if q.get('material')==mat):errors.append('Missing '+uv+' in '+str(l.get('name','layer')))
        if r==8192 and (l.get('mode','UV')!='UV' or l.get('zone','All')!='All' or l.get('decal')):errors.append('8K is only supported for UV-space, all-surface paint without projected decals. Choose 4K or lower.')
        if r not in (0,512,1024,2048,4096,8192):errors.append('Unsupported layer resolution.');continue
        key=(mat,tuple(sorted(set(meshes))))
        if key not in groups:
            groups.add(key);info=info or g.info();size=info['materials'][mat]['size'] or [1024,1024];factor=(r/max(size)) if r else 1;memory+=max(1,round(size[0]*factor))*max(1,round(size[1]*factor))*4
    if not groups:errors.append('Enable at least one paint layer.')
    if d.get('extensionsRequired'):warnings.append('Required GLB extensions: '+', '.join(d['extensionsRequired'])+'; verify target viewer support.')
    if memory>=256*1024**2:warnings.append('Large texture output: baking and decoding require substantially more RAM than the raw RGBA estimate.')
    return {'errors':list(dict.fromkeys(errors)),'warnings':warnings,'estimatedRGBABytes':memory,'groups':len(groups)}

class Workspace:
    def __init__(self,root=None):
        self.root=Path(root or os.environ.get('REBEL_WORKSPACE_PATH',str(Path.home()/'.rebel_livery_studio'/'workspace')));self.lock=threading.RLock()
    def _read(self,name,default):
        try:return json.loads((self.root/name).read_text(encoding='utf-8'))
        except (OSError,ValueError):return copy.deepcopy(default)
    def _write(self,name,data):
        self.root.mkdir(parents=True,exist_ok=True);atomic(self.root/name,json.dumps(data,ensure_ascii=False).encode())
    def preferences(self,p=None):
        with self.lock:
            old={**DEFAULT_PREFS,**self._read('preferences.json',{})}
            if p is not None:
                if p.get('mode') not in ('Simple','Advanced','Expert'):raise ValueError('Invalid workspace mode')
                old={k:p.get(k,v) for k,v in DEFAULT_PREFS.items()}
                layout=p.get('layout',{})
                if isinstance(layout,dict):
                    safe_layout={k:[int(v[0]),int(v[1])] for k,v in layout.items() if re.fullmatch(r'[A-Za-z][A-Za-z0-9]{1,40}',k) and isinstance(v,list) and len(v)==2 and all(isinstance(n,(int,float)) and 200<=n<=4000 for n in v)}
                    if safe_layout:old['layout']=safe_layout
                self._write('preferences.json',old)
            return old
    def list(self):
        with self.lock:return self._read('index.json',[])
    def save(self,g,digest,name,layers,thumbnail=None,thumbnail_kind=None):
        if not isinstance(layers,list) or not 1<=len(layers)<=32:raise ValueError('Invalid project layers')
        # Source bytes are supplied separately by server's original import; do not re-encode for checksum.
        with self.lock:
            items=self.list();key=hashlib.sha256(json.dumps([digest,str(name)[:200],layers],sort_keys=True).encode()).hexdigest()
            existing=next((i for i in items if i['key']==key),None)
            if existing:
                if thumbnail and not existing.get('thumbnail') and self._thumb(existing['id'],thumbnail):
                    existing.update(thumbnail=True,thumbnailKind='Applied');self._write('index.json',items)
                return {'saved':True,'id':existing['id']}
            rid=uuid.uuid4().hex;source=self.root/'sources'/f'{digest}.glb'
            if hashlib.sha256(g).hexdigest()!=digest:raise ValueError('Source checksum mismatch')
            source.parent.mkdir(parents=True,exist_ok=True)
            if not source.exists():atomic(source,g)
            self._write(f'{rid}.json',{'version':2,'name':str(name)[:200],'sha256':digest,'layers':layers})
            items.insert(0,{'id':rid,'key':key,'name':str(name)[:200],'sha256':digest,'created':time.time()})
            if thumbnail and self._thumb(rid,thumbnail):items[0].update(thumbnail=True,thumbnailKind='Applied')
            self._write('index.json',items[:20])
            for item in items[20:]:
                (self.root/(item['id']+'.json')).unlink(missing_ok=True);(self.root/(item['id']+'.png')).unlink(missing_ok=True)
            keep={i['sha256'] for i in items[:20]}
            for path in (self.root/'sources').glob('*.glb'):
                if path.stem not in keep:path.unlink(missing_ok=True)
            return {'saved':True,'id':rid}
    def _thumb(self,rid,value):
        try:
            if not isinstance(value,str) or len(value)>1024*1024:return False
            data=base64.b64decode(value.split(",",1)[-1],validate=True)
            with Image.open(io.BytesIO(data)) as im:
                if max(im.size)>1024:return False
                im=im.convert("RGBA");im.thumbnail((320,220));buf=io.BytesIO();im.save(buf,format="PNG")
            atomic(self.root/(rid+".png"),buf.getvalue());return True
        except (ValueError,OSError,TypeError):return False
    def thumbnail(self,rid):
        if not re.fullmatch("[0-9a-f]{32}",rid):raise ValueError("Invalid revision ID")
        with self.lock:return (self.root/(rid+".png")).read_bytes()
    def load(self,rid):
        if not re.fullmatch('[0-9a-f]{32}',rid):raise ValueError('Invalid revision ID')
        with self.lock:
            p=self._read(rid+'.json',None)
            if p is None:raise ValueError('Revision not found')
            raw=(self.root/'sources'/f"{p['sha256']}.glb").read_bytes()
            if hashlib.sha256(raw).hexdigest()!=p['sha256']:raise ValueError('Stored source checksum mismatch')
            import base64
            return {**p,'source':'data:application/octet-stream;base64,'+base64.b64encode(raw).decode()}


def highlight(g,material,meshes,forward='+Z'):
    from .engine import encode,png
    from .rendering import Preview
    d=copy.deepcopy(g.doc); mats=d.setdefault('materials',[])
    for color in ([.08,.70,.35,1],[.23,.26,.30,1]):
        mats.append({'pbrMetallicRoughness':{'baseColorFactor':color,'roughnessFactor':1,'metallicFactor':0},'doubleSided':True})
    for mi,m in enumerate(d.get('meshes',[])):
        for p in m['primitives']:
            p['material']=len(mats)-(2 if mi in meshes and p.get('material')==material else 1)
    return png(Preview(GLB(encode(d,g.binary,g.other))).render('three-quarter',640,forward,'studio'))


def validate_export(g,source=None):
    """Structural and source-preservation checks, not a full Khronos conformance validator."""
    d=g.doc
    for v in d.get('bufferViews',[]):
        offset=v.get('byteOffset',0);length=v['byteLength']
        if v.get('buffer')!=0 or offset<0 or length<0 or offset+length>len(g.binary):raise ValueError('Export contains an invalid buffer view')
    for t in d.get('textures',[]):
        if 'source' in t and not 0<=t['source']<len(d.get('images',[])):raise ValueError('Invalid texture image reference')
    for i in range(len(d.get('images',[]))):
        # Some imported compressed images are deliberately preserved; standard embedded images are checked.
        if d['images'][i].get('mimeType') in ('image/png','image/jpeg','image/webp') or d['images'][i].get('uri','').startswith(('data:image/png','data:image/jpeg','data:image/webp')):g.image(i)
    if source:
        for k in ('nodes','accessors','scenes'):
            if d.get(k)!=source.doc.get(k):raise ValueError('Export changed original '+k)
        if not g.binary.startswith(source.binary):raise ValueError('Export altered original binary data')
        if len(d.get('meshes',[]))!=len(source.doc.get('meshes',[])):raise ValueError('Export changed mesh count')
        for a,b in zip(d.get('meshes',[]),source.doc.get('meshes',[])):
            if len(a['primitives'])!=len(b['primitives']):raise ValueError('Export changed primitive count')
            for p,q in zip(a['primitives'],b['primitives']):
                if {k:v for k,v in p.items() if k!='material'}!={k:v for k,v in q.items() if k!='material'}:raise ValueError('Export changed primitive geometry')
    return {'valid':True,'meshCount':len(d.get('meshes',[])),'images':len(d.get('images',[]))}
