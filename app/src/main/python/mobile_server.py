"""Mobile-only, authenticated loopback API; no desktop server is exposed."""
import base64, copy, hashlib, hmac, io, json, mimetypes, os, re, secrets, threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from PIL import Image
from livery.engine import GLB, PALETTES, PATTERNS, DEFAULT, settings, generate, png
from livery.catalog import SIGNATURES, FINISHES, FAMILIES
from livery.lab import LAB_DEFAULT
from livery.numeric import BACKEND
from livery.workspace import Workspace, preflight
from livery.jobs import BakeQueue
from livery.preview_cache import PreviewCache
from livery.fleet import decode, atomic
from livery import assist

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

def limited_layers(g,layers,cap,resolution):
    if resolution not in PROFILES.values() or resolution>cap:raise ValueError('Texture quality exceeds the current mobile memory profile.')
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
    if check['estimatedRGBABytes']>32*MiB:raise ValueError('Combined output exceeds mobile texture budget; use lower quality.')
    return layers

class MobileServer(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,root,web,total=4096,available=1800,low_ram=False):
        super().__init__(('127.0.0.1',0),Handler);self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True);self.web=Path(web);self.token=secrets.token_hex(32);self.lock=threading.RLock();self.queue=BakeQueue();self.cache=PreviewCache(self.root/'preview-cache',limit=24*MiB);self.recovery_error=None;self.workspace=Workspace(self.root/'workspace');self.raw=None;self.g=None;self.report=None;self.name='';self.sha=None;self.layers=[];self.rev=None;self.total=int(total);self.available=int(available);self.low_ram=bool(low_ram);self.profile_path=self.root/'profile.json';self.profile='Balanced'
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
    def state(self):return {'name':self.name,'sha256':self.sha,'analysis':self.report,'layers':self.layers,'revision':self.rev,'profile':self.profile,'cap':self.cap,'resolution':self.resolution,'memory':{'totalMiB':self.total,'availableMiB':self.available,'lowRam':self.low_ram},'numericBackend':BACKEND,'recoveryError':self.recovery_error,'revisions':self.workspace.list(),'jobs':self.queue.list()}
    def import_data(self,raw,name,project=None):
        g=source_check(raw,self.cap);report=assist.inspect(g);sha=hashlib.sha256(raw).hexdigest();layers=copy.deepcopy(project['layers']) if project else []
        if project:
            # Keep exact desktop settings on disk, only clamp a copy during baking.
            if any(not isinstance(l,dict) or not isinstance(l.get('settings'),dict) or not isinstance(l.get('meshes'),list) for l in layers):raise ValueError('Invalid project layers')
            check=preflight(g,layers)
            if check['errors']:raise ValueError('; '.join(check['errors']))
        self.raw,self.g,self.report,self.sha,self.name,self.layers,self.rev=raw,g,report,sha,str(name)[:180],layers,None
        if layers:self.checkpoint()
        else:
            # Save even an unpainted import via a disabled placeholder? Keep separate latest import marker.
            source=self.root/'last-import.glb';atomic(source,raw);atomic(self.root/'last-import.json',json.dumps({'name':self.name,'sha256':sha}).encode());atomic(self.root/'active.json',json.dumps({'import':True}).encode())
        return self.state()
    def checkpoint(self):
        self.rev=self.workspace.save(self.raw,self.sha,self.name,self.layers)['id'];atomic(self.root/'active.json',json.dumps({'revision':self.rev}).encode());return self.rev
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
            if p=='/api/config':return self.send({'patterns':PATTERNS,'palettes':PALETTES,'signatures':SIGNATURES,'finishes':list(dict.fromkeys(['Original','Matte','Gloss',*FINISHES])),'defaults':{**DEFAULT,**LAB_DEFAULT},'families':FAMILIES,'profiles':PROFILES})
            if p=='/api/jobs':return self.send(s.queue.list())
            if p=='/api/state':
                with s.lock:return self.send(s.state())
            if p=='/api/source':
                with s.lock:
                    if s.raw is None:raise ValueError('Import an aircraft first')
                    return self.send(s.raw,'model/gltf-binary')
            m=re.fullmatch(r'/api/download/(job|project)/([0-9a-f]{32})',p)
            if m:
                kind,k=m.groups()
                if kind=='job':return self.send(s.queue.download(k),'model/gltf-binary')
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
            if p=='/api/job/dismiss':s.queue.dismiss(json.loads(raw)['id']);return self.send({'ok':True})
            with s.lock:
                if s.busy() and p not in ('/api/memory',):raise ValueError('Finish or cancel the active bake before editing.')
                if p=='/api/import':
                    from urllib.parse import unquote
                    return self.send(s.import_data(raw,unquote(self.headers.get('X-Aircraft-Name','aircraft.glb'))))
                if p=='/api/project/import':
                    data,project=project_decode(raw);return self.send(s.import_data(data,project.get('name','Aircraft'),project))
                q=json.loads(raw)
                if p=='/api/memory':s.available=max(0,min(s.total,int(q['availableMiB'])));return self.send({'cap':s.cap,'resolution':s.resolution})
                if p=='/api/profile':
                    profile=q['profile'];
                    if profile not in PROFILES or PROFILES[profile]>s.cap:raise ValueError('Not enough available memory for that profile')
                    s.profile=profile;atomic(s.profile_path,json.dumps({'profile':profile}).encode());return self.send(s.state())
                if p=='/api/pattern':
                    size=int(q.get('size',128));
                    if size not in (96,128,384):raise ValueError('Unsupported preview size')
                    return self.send(s.cache.get({'mobile':1,'numeric':BACKEND,'size':size,'settings':q['settings']},lambda:png(generate((size,size),q['settings']))),'image/png')
                if p=='/api/project/open':
                    project=s.workspace.load(q['id']);data,project=project_decode(json.dumps(project).encode());return self.send(s.import_data(data,project['name'],project))
                if s.g is None:raise ValueError('Import an aircraft first')
                if q.get('sha256')!=s.sha:raise ValueError('Aircraft changed; reopen the editor')
                if p=='/api/apply':
                    req={**q,'resolution':s.resolution};report={**s.report,'forward':q.get('forward',s.report['forward'])};
                    if report['forward'] not in ('+X','-X','+Z','-Z'):raise ValueError('Invalid forward axis')
                    plan=assist.plan(s.g,report,req);layers=limited_layers(s.g,plan['layers'],s.cap,s.resolution);s.layers=layers;s.checkpoint();return self.send({**s.state(),'warnings':plan['warnings']})
                if p=='/api/bake':
                    layers=limited_layers(s.g,s.layers,s.cap,s.resolution);s.checkpoint();return self.send(s.queue.submit(s.g,layers,mobile_decode,s.name,False))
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
