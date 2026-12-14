"""Mobile-only, authenticated loopback API; no desktop server is exposed."""
import base64, copy, hashlib, hmac, io, json, mimetypes, os, re, secrets, threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from PIL import Image
from livery.engine import GLB, PALETTES, PATTERNS, DEFAULT, settings, generate, png
from livery.catalog import SIGNATURES, FINISHES, FAMILIES, GROUPS, LEGACY_VARIANTS, PALETTE_LEGACY, PLATED_FINISHES
from livery.lab import LAB_DEFAULT
from livery.numeric import BACKEND
from livery.workspace import Workspace, preflight
from livery.jobs import BakeQueue
from livery.preview_cache import PreviewCache
from livery.fleet import decode, atomic
from livery import assist
from mobile_design import DesignLibrary, DraftCache, edit_layers
from mobile_livery import ArtworkLibrary, INSIGNIA, CATEGORIES, WEAR_PRESETS, WEAR_KEYS, ANCHORS, art_spec, artwork, decal_layers, wear_layers, wear_values, placement
from livery.advanced import Scene
from livery.markings import weather
from livery.rendering import Preview
from mobile_workshop import Collections
from mobile_automotive import PaintLibrary
from livery.hybrid import catalog as hybrid_catalog
from livery.automotive import PRESETS as AUTO_PRESETS,LAYOUTS as AUTO_LAYOUTS,RANGES as AUTO_RANGES,carrier as auto_carrier
from livery.workshop import RELIEFS,RARITIES
from mobile_effects import EffectsLibrary,validate_layers,layers_for
from livery.effects import PRESETS as EFFECT_PRESETS,CATEGORIES as EFFECT_CATEGORIES,RANGES as EFFECT_RANGES,ENVIRONMENTS as EFFECT_ENVIRONMENTS
from mobile_graphics import GraphicsQueue, GraphicsLibrary, PHOTO_PRESETS, VIEWS, MAPS, material_layers, graphics_budget, asset_options, pair_material, produce

MiB=1024**2
PROFILES={'Lite':512,'Balanced':1024,'Performance':2048}
ASSETS={'/':'index.html','/index.html':'index.html','/mobile.js':'mobile.js','/mobile.css':'mobile.css','/viewer.js':'viewer.js','/camo-sample.js':'camo-sample.js'}

def device_cap(total,available,low_ram=False):
    if low_ram or total<2800 or available<650:return 512
    if total<5500 or available<1800:return 1024
    return 2048

def source_check(raw,cap=2048):
    if len(raw)>(24 if cap==512 else 48)*MiB:raise ValueError('GLB exceeds current mobile model budget. Reduce the model size on desktop.')
    g=GLB(raw);d=g.doc
    if sum(a.get('count',0) for a in d.get('accessors',[]))>5_000_000:raise ValueError('Model has too many accessor elements for mobile.')
    pixels=0
    for im in d.get('images',[]):
        if 'bufferView' in im:
            v=d['bufferViews'][im['bufferView']];off=v.get('byteOffset',0);data=g.binary[off:off+v['byteLength']]
        elif im.get('uri','').startswith('data:'):data=base64.b64decode(im['uri'].split(',',1)[1],validate=True)
        else:raise ValueError('Only embedded textures supported')
        with Image.open(io.BytesIO(data)) as image:
            w,h=image.size;pixels+=w*h
            if max(w,h)>(4096 if cap==2048 else 2048) or pixels>(16_777_216 if cap==2048 else 8_388_608):raise ValueError('Original textures exceed current mobile memory budget. Resize on desktop first.')
    g.mobile_source=True
    return g

def project_decode(raw):
    if len(raw)>80*MiB:raise ValueError('Mobile project limit: 80 MiB')
    p=json.loads(raw)
    if p.get('version')!=2 or not isinstance(p.get('source'),str) or not isinstance(p.get('layers'),list) or not 1<=len(p['layers'])<=32:raise ValueError('Expected a desktop version 2 .livery project')
    data=base64.b64decode(p['source'].split(',',1)[-1],validate=True)
    if hashlib.sha256(data).hexdigest()!=p.get('sha256'):raise ValueError('Project source checksum mismatch')
    return data,p

def mobile_decode(value):
    if not value:return None
    if len(value)>12*MiB:raise ValueError("Embedded artwork exceeds mobile limit")
    with Image.open(io.BytesIO(base64.b64decode(value.split(",",1)[-1],validate=True))) as im:
        if max(im.size)>2048:raise ValueError("Embedded artwork exceeds 2048px")
        return im.copy()

def artwork_budget(layers):
    # Bound snapshot, undo and export memory independently of PNG pixel counts.
    total=sum(len((l.get('decal') or {}).get('image') or '') for l in layers)
    if total>8*MiB:raise ValueError('Combined embedded decals exceed 8 MiB; use smaller PNGs or fewer copies.')

def limited_layers(g,layers,cap,resolution):
    if resolution not in PROFILES.values() or resolution>cap:raise ValueError('Texture quality exceeds the current mobile memory profile.')
    artwork_budget(layers);graphics_budget(layers)
    layers=copy.deepcopy(layers)
    for l in layers:
        l['settings']=settings({**l['settings'],'resolution':resolution})
        for k in ('imported','mask'):
            if l.get(k):
                if len(l[k])>12*MiB:raise ValueError('Embedded layer artwork exceeds mobile limit')
                image=mobile_decode(l[k])
                if max(image.size)>2048:raise ValueError('Embedded layer artwork exceeds 2048px')
        if (l.get('decal') or {}).get('image'): # decoder still validates any data at bake time
            mobile_decode(l['decal']['image'])
    check=preflight(g,layers)
    if check['errors']:raise ValueError('; '.join(check['errors']))
    # Account for extra material maps as well as painted base-color textures.
    extra=sum(resolution**2*4*(int(any(k in l['materialEdit'] for k in ('roughness','metallic','roughness_image','metallic_image')))+int('normal_image' in l['materialEdit'])) for l in layers if l.get('materialEdit'))
    extra+=sum(resolution**2*4 for l in layers if l.get('specialEffect') and l['specialEffect'].get('emission') and l.get('enabled',True))
    for l in layers:
        if l.get('enabled',True) and l.get('specialEffect',{}).get('workshop'):
            w=l['specialEffect']['workshop'];maps=w.get('maps',{});n=int(w.get('relief','None')!='None' or 'normal' in maps)+int('roughness' in maps or 'metallic' in maps)+int('emissive' in maps or bool(w.get('mix')))
            extra+=min(resolution,1024)**2*4*n
    for l in layers:
        a=l.get('specialEffect',{}).get('automotive')
        if a and l.get('enabled',True):
            extra+=resolution**2*4*(1+int(bool(a.get('orangePeel')) or a.get('hybrid',{}).get('relief','None')!='None'))
            if a.get('hybrid') and resolution>1024:raise ValueError('Hybrid coating limited to 1024px on mobile')
            if a.get('layout','None')!='None' and resolution>1024:raise ValueError('Spatial automotive graphics limited to 1024px on mobile')
    if check['estimatedRGBABytes']+extra>32*MiB:raise ValueError('Combined output exceeds mobile texture budget; use lower quality.')
    return layers

class MobileServer(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,root,web,total=4096,available=1800,low_ram=False):
        super().__init__(('127.0.0.1',0),Handler);self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True);self.web=Path(web);self.token=secrets.token_hex(32);self.lock=threading.RLock();self.queue=GraphicsQueue();self.graphics=GraphicsLibrary(self.root);self.effects=EffectsLibrary(self.root);self.automotive=PaintLibrary(self.root);self.collections=Collections(self.root);self.cache=PreviewCache(self.root/'preview-cache',limit=24*MiB);self.recovery_error=None;self.workspace=Workspace(self.root/'workspace');self.raw=None;self.g=None;self.report=None;self.name='';self.sha=None;self.layers=[];self.rev=None;self.total=int(total);self.available=int(available);self.low_ram=bool(low_ram);self.library=DesignLibrary(self.root);self.artwork=ArtworkLibrary(self.root);self.job_revisions={};self.draft_cache=DraftCache(self.root/'draft-cache');self.undo=[];self.redo=[];self.draft_jobs=set();self.profile_path=self.root/'profile.json';self.profile='Balanced'
        try:self.profile=json.loads(self.profile_path.read_text())['profile']
        except (OSError,ValueError,KeyError):pass
        if self.profile not in PROFILES:self.profile='Balanced'
        self.profile=min(PROFILES,key=lambda p: abs(PROFILES[p]-min(PROFILES[self.profile],self.cap)))
    @property
    def cap(self):return device_cap(self.total,self.available,self.low_ram)
    @property
    def resolution(self):return min(PROFILES[self.profile],self.cap)
    @property
    def url(self):return f'http://127.0.0.1:{self.server_port}/'
    def busy(self):return any(j['state'] in ('queued','running','cancelling') for j in self.queue.list())
    def state(self):return {'name':self.name,'sha256':self.sha,'analysis':self.report,'layers':self.layers,'revision':self.rev,'profile':self.profile,'cap':self.cap,'resolution':self.resolution,'memory':{'totalMiB':self.total,'availableMiB':self.available,'lowRam':self.low_ram},'numericBackend':BACKEND,'recoveryError':self.recovery_error,'revisions':self.workspace.list(),'jobs':self.queue.list(),'canUndo':bool(self.undo),'canRedo':bool(self.redo)}
    def import_data(self,raw,name,project=None):
        g=source_check(raw,self.cap);report=assist.inspect(g);sha=hashlib.sha256(raw).hexdigest();layers=copy.deepcopy(project['layers']) if project else []
        if project:
            graphics_budget(layers);artwork_budget(layers);validate_layers(g,report,layers)
            for l in layers:
                if l.get('materialEdit') is not None:assist.select(report,[[l['material'],m] for m in l['meshes']])
            # Keep exact desktop settings on disk, only clamp a copy during baking.
            if any(not isinstance(l,dict) or not isinstance(l.get('settings'),dict) or not isinstance(l.get('meshes'),list) for l in layers):raise ValueError('Invalid project layers')
            check=preflight(g,[{**l,'enabled':True,'group_enabled':True} for l in layers])
            if check['errors']:raise ValueError('; '.join(check['errors']))
        self.raw,self.g,self.report,self.sha,self.name,self.layers,self.rev=raw,g,report,sha,str(name)[:180],layers,None
        self.undo=[];self.redo=[]
        if layers:self.checkpoint()
        else:
            # Save even an unpainted import via a disabled placeholder? Keep separate latest import marker.
            source=self.root/'last-import.glb';atomic(source,raw);atomic(self.root/'last-import.json',json.dumps({'name':self.name,'sha256':sha}).encode());atomic(self.root/'active.json',json.dumps({'import':True}).encode())
        return self.state()
    def checkpoint(self):
        if not self.layers:
            atomic(self.root/'last-import.glb',self.raw);atomic(self.root/'last-import.json',json.dumps({'name':self.name,'sha256':self.sha}).encode());atomic(self.root/'active.json',b'{"import":true}');self.rev=None;return None
        self.rev=self.workspace.save(self.raw,self.sha,self.name,self.layers)['id'];atomic(self.root/'active.json',json.dumps({'revision':self.rev}).encode());return self.rev
    def commit_layers(self,layers,record=True):
        if len(layers)>32:raise ValueError('Maximum 32 layers')
        artwork_budget(layers);graphics_budget(layers);validate_layers(self.g,self.report,layers)
        for l in layers:
            if l.get('materialEdit') is not None:assist.select(self.report,[[l['material'],m] for m in l['meshes']])
        if layers:
            # Check even hidden layers; retain desktop resolution settings on disk.
            check=preflight(self.g,[{**l,'enabled':True,'group_enabled':True} for l in layers])
            if check['errors']:raise ValueError('; '.join(check['errors']))
        old=self.layers;self.layers=copy.deepcopy(layers)
        try:self.checkpoint()
        except Exception:self.layers=old;raise
        if record:
            self.undo=(self.undo+[old])[-12:];self.redo=[]
            while len(self.undo)>1 and sum(len(json.dumps(stack)) for stack in self.undo)>16*MiB:self.undo.pop(0)
    def history(self,action):
        src,dst=(self.undo,self.redo) if action=='undo' else (self.redo,self.undo)
        if not src:raise ValueError('No '+action+' history')
        old=self.layers;self.commit_layers(src[-1],False);src.pop();dst.append(old)
    def recover(self):
        try:
            active=json.loads((self.root/'active.json').read_text());rid=active.get('revision')
            if rid:
                p=self.workspace.load(rid);raw,p=project_decode(json.dumps(p).encode());self.import_data(raw,p['name'],p)
            elif active.get('import'):
                raw=(self.root/'last-import.glb').read_bytes();meta=json.loads((self.root/'last-import.json').read_text());
                if hashlib.sha256(raw).hexdigest()!=meta['sha256']:raise ValueError('Recovery checksum mismatch')
                self.import_data(raw,meta['name'])
        except FileNotFoundError:pass
        except (OSError,ValueError,KeyError,TypeError) as e:self.recovery_error=str(e)
    def server_close(self):self.queue.close();super().server_close()

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def send(self,data,typ='application/json',status=200):
        if not isinstance(data,bytes):data=json.dumps(data,allow_nan=False).encode()
        self.send_response(status);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; connect-src 'self' data: blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'");self.end_headers();self.wfile.write(data)
    def permitted(self):
        s=self.server;host=f'127.0.0.1:{s.server_port}';cookies=dict(x.strip().split('=',1) for x in self.headers.get('Cookie','').split(';') if '=' in x)
        return self.headers.get('Host')==host and self.headers.get('Origin') in (None,'http://'+host) and hmac.compare_digest(cookies.get('rebel_session',''),s.token)
    def fail(self,e,status=400):
        try:self.send({'error':str(e)[:500]},status=status)
        except (BrokenPipeError,ConnectionResetError):pass
    def do_GET(self):
        if not self.permitted():return self.fail('Private application session required',403)
        s=self.server;p=urlsplit(self.path).path
        try:
            if p in ASSETS:
                path=s.web/ASSETS[p];return self.send(path.read_bytes(),mimetypes.guess_type(path)[0] or 'application/octet-stream')
            if p=='/api/config':return self.send({'mobileVersion':'0.9.0','hybridPresets':hybrid_catalog(),'automotivePresets':AUTO_PRESETS,'automotiveLayouts':AUTO_LAYOUTS,'automotiveRanges':AUTO_RANGES,'workshopReliefs':RELIEFS,'workshopRarities':RARITIES,'effectPresets':EFFECT_PRESETS,'effectCategories':EFFECT_CATEGORIES,'effectRanges':EFFECT_RANGES,'effectEnvironments':EFFECT_ENVIRONMENTS,'photoPresets':PHOTO_PRESETS,'photoViews':list(VIEWS),'materialMaps':MAPS,'markings':INSIGNIA,'markingCategories':CATEGORIES,'anchors':list(ANCHORS),'wearPresets':WEAR_PRESETS,'wearKeys':WEAR_KEYS,'patterns':PATTERNS,'palettes':PALETTES,'signatures':SIGNATURES,'finishes':list(dict.fromkeys(['Original','Matte','Gloss',*FINISHES])),'defaults':{**DEFAULT,**LAB_DEFAULT},'families':FAMILIES,'paletteGroups':{'Classic': [p for p in PALETTES if not any(p in names for names in GROUPS.values())],**GROUPS},'legacyPatterns':LEGACY_VARIANTS,'legacyPalettes':PALETTE_LEGACY,'platedFinishes':list(PLATED_FINISHES),'profiles':PROFILES})
            if p=='/api/jobs':return self.send([{**j,'draft':j['id'] in s.draft_jobs} for j in s.queue.list()])
            if p=='/api/workshop/collections':
                with s.lock:return self.send(s.collections.read())
            m=re.fullmatch(r'/api/download/collection/([0-9a-f]{32})',p)
            if m:
                with s.lock:return self.send(s.collections.export(m[1]))
            if p=='/api/automotive/library':
                with s.lock:return self.send(s.automotive.read())
            if p in ('/api/automotive/package','/api/download/automotive/00000000000000000000000000000000'):
                with s.lock:return self.send(s.automotive.package())
            if p=='/api/effects/library':
                with s.lock:return self.send(s.effects.read())
            if p=='/api/graphics/library':
                with s.lock:return self.send(s.graphics.read())
            if p=='/api/graphics/materials':
                with s.lock:
                    if s.g is None:raise ValueError('Import an aircraft first')
                    return self.send({'materials':s.g.info()['materials'],'surfaces':s.report['surfaces']})
            m=re.fullmatch(r'/api/download/asset/([0-9a-f]{32})',p)
            if m:
                j=s.queue.status(m[1])
                if not j.get('asset'):raise ValueError('Not a graphics asset')
                return self.send(s.queue.download(m[1]),j['mime'])
            if p=='/api/library':
                with s.lock:return self.send(s.library.read())
            if p=='/api/artwork':
                with s.lock:return self.send(s.artwork.read())
            m=re.fullmatch(r'/api/artwork/image/([0-9a-f]{64})',p)
            if m:
                with s.lock:return self.send(s.artwork.image(m[1]),'image/png')
            m=re.fullmatch(r'/api/project/thumb/([0-9a-f]{32})',p)
            if m:return self.send(s.workspace.thumbnail(m[1]),'image/png')
            if p=='/api/performance':return self.send({'previewCacheHits':s.cache.hits,'previewCacheMisses':s.cache.misses,'previewCacheBytes':sum(f.stat().st_size for f in s.cache.root.glob('*.png')),'automotiveCacheHits':s.automotive.cache.hits,'automotiveCacheBytes':sum(f.stat().st_size for f in s.automotive.cache.root.glob('*.png')),'effectCacheHits':s.effects.cache.hits,'effectCacheBytes':sum(f.stat().st_size for f in s.effects.cache.root.glob('*.png')),'photoCacheHits':s.graphics.cache.hits,'photoCacheBytes':sum(f.stat().st_size for f in s.graphics.cache.root.glob('*.png')),'draftCacheHits':s.draft_cache.hits,'draftCacheBytes':sum(f.stat().st_size for f in s.draft_cache.root.glob('*.glb'))})
            if p=='/api/state':
                with s.lock:return self.send(s.state())
            if p=='/api/source':
                with s.lock:
                    if s.raw is None:raise ValueError('Import an aircraft first')
                    return self.send(s.raw,'model/gltf-binary')
            m=re.fullmatch(r'/api/download/(job|project|preview)/([0-9a-f]{32})',p)
            if m:
                kind,k=m.groups()
                if kind in ('job','preview'):
                    if s.queue.status(k).get('asset'):raise ValueError('Use graphics asset download')
                    if (kind=='preview')!=(k in s.draft_jobs):raise ValueError('Draft previews cannot be exported')
                    return self.send(s.queue.download(k),'model/gltf-binary')
                return self.send(s.workspace.load(k))
            return self.fail('Not found',404)
        except (ValueError,KeyError,OSError,IndexError,TypeError) as e:return self.fail(e)
    def do_POST(self):
        if not self.permitted():return self.fail('Private application session required',403)
        s=self.server;p=urlsplit(self.path).path
        try:
            n=int(self.headers.get('Content-Length',0));limit=80*MiB if p=='/api/project/import' else 48*MiB if p=='/api/import' else 12*MiB
            if not 0<n<=limit:raise ValueError('Request exceeds mobile size limit')
            raw=self.rfile.read(n)
            if len(raw)!=n:raise ValueError('Incomplete request')
            if p=='/api/job/cancel':return self.send(s.queue.cancel(json.loads(raw)['id']))
            if p=='/api/job/dismiss':
                k=json.loads(raw)['id'];s.queue.dismiss(k);s.draft_jobs.discard(k);s.job_revisions.pop(k,None);return self.send({'ok':True})
            with s.lock:
                if s.busy() and p not in ('/api/memory',):raise ValueError('Finish or cancel the active bake before editing.')
                if p=='/api/import':
                    from urllib.parse import unquote
                    return self.send(s.import_data(raw,unquote(self.headers.get('X-Aircraft-Name','aircraft.glb'))))
                if p=='/api/project/import':
                    data,project=project_decode(raw);return self.send(s.import_data(data,project.get('name','Aircraft'),project))
                if p=='/api/graphics/background':
                    from urllib.parse import unquote
                    return self.send(s.graphics.upload(raw,unquote(self.headers.get('X-Artwork-Name','Background'))))
                if p=='/api/artwork/upload':
                    from urllib.parse import unquote
                    return self.send(s.artwork.upload(raw,unquote(self.headers.get('X-Artwork-Name','Artwork.png'))))
                q=json.loads(raw)
                if p=='/api/workshop/collections':return self.send(s.collections.change(q))
                if p=='/api/automotive/library':return self.send(s.automotive.change(q))
                if p=='/api/automotive/preview':return self.send(s.automotive.preview(q),'image/png')
                if p=='/api/effects/library':return self.send(s.effects.change(q))
                if p=='/api/effects/preview':return self.send(s.effects.preview(q),'image/png')
                if p=='/api/graphics/library':return self.send(s.graphics.change(q,s.cap))
                if p=='/api/artwork':return self.send(s.artwork.change(q))
                if p=='/api/marking/preview':
                    spec=art_spec(q);return self.send(s.cache.get({'artV':1,'art':spec},lambda:png(artwork(spec))),'image/png')
                if p=='/api/weather/preview':
                    from PIL import ImageDraw
                    wear=wear_values(q['wear']);im=Image.new('RGBA',(256,160),'#82909a');d=ImageDraw.Draw(im)
                    for y in range(0,160,40):d.line((0,y,256,y),fill='#4f5e67',width=2)
                    for x in range(0,256,64):d.line((x,0,x,160),fill='#4f5e67',width=2)
                    return self.send(png(weather(im,im,{**wear,'seed':42})),'image/png')
                if p=='/api/memory':s.available=max(0,min(s.total,int(q['availableMiB'])));return self.send({'cap':s.cap,'resolution':s.resolution})
                if p=='/api/profile':
                    profile=q['profile'];
                    if profile not in PROFILES or PROFILES[profile]>s.cap:raise ValueError('Not enough available memory for that profile')
                    s.profile=profile;atomic(s.profile_path,json.dumps({'profile':profile}).encode());return self.send(s.state())
                if p=='/api/library':return self.send(s.library.change(q))
                if p=='/api/pattern':
                    size=int(q.get('size',128));
                    if size not in (96,128,384):raise ValueError('Unsupported preview size')
                    return self.send(s.cache.get({'mobile':2,'numeric':BACKEND,'size':size,'settings':q['settings']},lambda:png(generate((size,size),q['settings']))),'image/png')
                if p=='/api/project/open':
                    project=s.workspace.load(q['id']);data,project=project_decode(json.dumps(project).encode());return self.send(s.import_data(data,project['name'],project))
                if s.g is None:raise ValueError('Import an aircraft first')
                if q.get('sha256')!=s.sha:raise ValueError('Aircraft changed; reopen the editor')
                if p in ('/api/automotive/add','/api/automotive/draft'):
                    q={**q,'name':q['formula']['preset']+' automotive','effect':auto_carrier(q['formula'])};p='/api/effects/draft' if p.endswith('draft') else '/api/effects/add'
                if p in ('/api/effects/add','/api/effects/draft'):
                    layers=s.layers+layers_for(s.g,s.report,q,s.resolution)
                    limited_layers(s.g,[{**l,'enabled':True,'group_enabled':True} for l in layers],s.cap,s.resolution)
                    if p=='/api/effects/draft':
                        layers=limited_layers(s.g,layers,s.cap,512);j=s.queue.submit(s.g,layers,mobile_decode,s.name+' (effect draft)',False,runner=s.draft_cache.runner(s.sha,s.queue.runner));s.draft_jobs.add(j['id']);return self.send(j)
                    s.commit_layers(layers)
                    try:
                        if 'automotive' not in q['effect']:s.effects.change({'action':'recent','effect':q['effect']})
                    except ValueError:pass # bounded library must not invalidate committed project
                    return self.send(s.state())
                if p=='/api/material/add':
                    layers=s.layers+material_layers(s.g,s.report,q,s.resolution)
                    limited_layers(s.g,[{**l,'enabled':True,'group_enabled':True} for l in layers],s.cap,s.resolution)
                    s.commit_layers(layers);return self.send(s.state())
                if p=='/api/graphics/submit':
                    opts=asset_options(q,s.cap)
                    if opts['kind'] in ('texture','comparison'):pair_material(s.g,opts['material'],opts['mesh'])
                    layers=limited_layers(s.g,s.layers,s.cap,s.resolution) if opts['source']=='current' and any(l.get('enabled',True) and l.get('group_enabled',True) for l in s.layers) else []
                    if opts['source']=='current' and q.get('draft') is True:
                        if opts['kind']!='photo' or opts['size']>512:raise ValueError('Draft is restricted to small photo previews')
                        if layers:layers=limited_layers(s.g,layers,s.cap,512)
                    background=s.graphics.background(opts['background']) if opts['background'] else None
                    # The render loop is bounded by the source complexity and current device profile.
                    triangles=sum(len(ids) for _,_,_,ids in Scene(s.g).parts)
                    if triangles>(120000 if s.cap==512 else 350000):raise ValueError('Model exceeds mobile photography triangle budget; use desktop')
                    model=s.g;cache=s.graphics.cache;mime='application/zip' if opts['kind']=='package' else 'image/png';suffix='.zip' if opts['kind']=='package' else '.png'
                    return self.send(s.queue.submit_asset(s.name+' · '+opts['kind'],mime,opts['filename']+suffix,lambda progress:produce(model,layers,mobile_decode,opts,background,cache,progress)))
                if p in ('/api/apply','/api/draft-bake'):
                    req={**q,'resolution':s.resolution};report={**s.report,'forward':q.get('forward',s.report['forward'])};
                    if report['forward'] not in ('+X','-X','+Z','-Z'):raise ValueError('Invalid forward axis')
                    if p=='/api/draft-bake':req['resolution']=512
                    plan=assist.plan(s.g,report,req);layers=limited_layers(s.g,plan['layers'],s.cap,req['resolution'])
                    if q.get('append'):layers=s.layers+layers
                    limited_layers(s.g,layers,s.cap,req['resolution'])
                    if p=='/api/draft-bake':
                        layers=limited_layers(s.g,layers,s.cap,512);j=s.queue.submit(s.g,layers,mobile_decode,s.name+' (draft)',False,runner=s.draft_cache.runner(s.sha,s.queue.runner));s.draft_jobs.add(j['id']);return self.send(j)
                    s.commit_layers(layers);return self.send({**s.state(),'warnings':plan['warnings']})
                if p=='/api/decal/pick':return self.send(placement(Scene(s.g),s.report,q))
                if p in ('/api/decal/add','/api/weather/add','/api/package/apply'):
                    if p=='/api/decal/add':extra=decal_layers(s.g,s.report,q,s.artwork,s.resolution)
                    elif p=='/api/weather/add':extra=wear_layers(s.report,q,s.resolution)
                    else:
                        package=next((x for x in s.artwork.read()['packages'] if x['name']==q['name']),None)
                        if not package:raise ValueError('Unknown marking package')
                        extra=[]
                        for entry in package['entries']:extra+=decal_layers(s.g,s.report,{**q,**entry},s.artwork,s.resolution)
                    layers=s.layers+extra
                    limited_layers(s.g,[{**l,'enabled':True,'group_enabled':True} for l in layers],s.cap,s.resolution)
                    s.commit_layers(layers);return self.send(s.state())
                if p=='/api/project/thumbnail':
                    k=q['id'];rid=s.job_revisions.get(k)
                    if not rid or rid!=s.rev or k in s.draft_jobs:raise ValueError('Thumbnail needs a final bake of the current revision')
                    if not any(r['id']==rid and r.get('thumbnail') for r in s.workspace.list()):
                        output=GLB(s.queue.download(k));image=Preview(output).render(size=192,forward=s.report['forward']);data=png(image);s.workspace.save(s.raw,s.sha,s.name,s.layers,base64.b64encode(data).decode())
                    return self.send(s.state())
                if p=='/api/layers':s.commit_layers(edit_layers(s.layers,q));return self.send(s.state())
                if p=='/api/history':
                    if q['action'] not in ('undo','redo'):raise ValueError('Invalid history action')
                    s.history(q['action']);return self.send(s.state())
                if p=='/api/highlight':return self.send(assist.highlight(s.g,assist.select(s.report,q['chosen']),s.report['forward']),'image/png')
                if p=='/api/bake':
                    draft=q.get('draft') is True;layers=limited_layers(s.g,s.layers,s.cap,512 if draft else s.resolution)
                    if not draft:s.checkpoint()
                    j=s.queue.submit(s.g,layers,mobile_decode,s.name+(' (draft)' if draft else ''),False,runner=s.draft_cache.runner(s.sha,s.queue.runner) if draft else None)
                    if draft:s.draft_jobs.add(j['id'])
                    else:s.job_revisions[j['id']]=s.rev
                    return self.send(j)
                if p=='/api/project/save':
                    if not s.layers:raise ValueError('Apply a design before saving a project')
                    return self.send({'id':s.checkpoint()})
                if p=='/api/diagnostics':return self.send(assist.diagnostics(s.g,s.report,q['chosen']))
                return self.fail('Not found',404)
        except MemoryError:return self.fail('Insufficient memory; use Lite profile')
        except Exception as e:return self.fail(e)

_instance=None

def start(root,web,total,available,low_ram):
    global _instance
    if _instance is None:
        _instance=MobileServer(root,web,total,available,low_ram);_instance.recover();threading.Thread(target=_instance.serve_forever,daemon=True,name='rebel-loopback').start()
    return json.dumps({'url':_instance.url,'token':_instance.token})

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--data',required=True);p.add_argument('--web',required=True);a=p.parse_args();print(start(a.data,a.web,8192,4000,False),flush=True);threading.Event().wait()
