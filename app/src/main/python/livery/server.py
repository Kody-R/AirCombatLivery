import base64, hashlib, io, json, mimetypes, threading, os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from PIL import Image
from .engine import GLB, PALETTES, PATTERNS, DEFAULT, generate, png
from .catalog import SIGNATURES, GROUPS, FAMILIES, FINISHES
from .lab import LAB_DEFAULT, BLENDS, contact_sheet
from .repack import repack
from .charts import chart_repack
from .markings import artwork, INSIGNIA
from .workflows import batch
from .fleet import Fleet, place_anchor
from .graphics_api import GraphicsDocuments
from urllib.parse import urlsplit,parse_qs
from .advanced import bake, Scene, ZONES, MODES
from .workspace import Workspace, analyze, preflight, highlight, validate_export
from .jobs import BakeQueue
from .preview_cache import PreviewCache
from . import assist
from .production import Production, CAMERAS, DEFAULT_PROFILE
from .release import Release, inspect_archive, quality_report
from .fleet import uid

ROOT=Path(os.environ.get('REBEL_DESKTOP_WEB',str(Path(__file__).resolve().parent.parent/'web')))
MAX=256*1024*1024
LIBRARY=Path(os.environ.get('REBEL_LIBRARY_PATH',str(Path.home()/'.rebel_livery_studio'/'library.json')))

def b64(x): return base64.b64encode(x).decode('ascii')
def decode_image(value):
    if not value: return None
    data=base64.b64decode(value.split(',',1)[-1],validate=True)
    if len(data)>32*1024*1024: raise ValueError('Image exceeds 32 MB')
    with Image.open(io.BytesIO(data)) as im:
        if max(im.size)>8192: raise ValueError('Image exceeds 8192 pixels')
        return im.copy()

class Server(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self):
        super().__init__(('127.0.0.1',0),Handler); self.model=None; self.digest=None; self.scene=None; self.lock=threading.Lock(); self.fleet=None; self.graphics=GraphicsDocuments(); self.workspace=Workspace(); self.raw_source=None; self.jobs=BakeQueue(); self.preview_cache=PreviewCache(); self.assist_profiles=assist.Profiles(self.workspace.root); self.release=Release(self)
    def server_close(self):
        self.release.close();self.jobs.close();super().server_close()
    def fleet_store(self):
        with self.lock:
            if self.fleet is None:self.fleet=Fleet()
            return self.fleet
    @property
    def url(self): return f'http://127.0.0.1:{self.server_port}/'

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def send(self,data,typ='application/json',status=200):
        if not isinstance(data,bytes): data=json.dumps(data).encode()
        self.send_response(status); self.send_header('Content-Type',typ); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.end_headers(); self.wfile.write(data)
    def allowed(self):
        expected=f'127.0.0.1:{self.server.server_port}'; return self.headers.get('Host')==expected and self.headers.get('Origin') in (None,'http://'+expected)
    def do_GET(self):
        if not self.allowed(): return self.send({'error':'Invalid origin'},status=403)
        if self.path=='/api/release/state':return self.send(self.server.release.state())
        if self.path=='/api/production/state':
            try:
                p=Production(self.server.fleet_store(),self.server.workspace);return self.send({'metadata':p.state(),'catalog':p.f.snapshot(),'storage':p.storage(),'cameras':CAMERAS,'defaultProfile':DEFAULT_PROFILE,'designs':assist.designs()})
            except (ValueError,OSError,KeyError) as e:return self.send({'error':str(e)},status=400)
        if self.path.startswith('/api/fleet/'):
            try:
                fleet=self.server.fleet_store();url=urlsplit(self.path);parts=url.path.split('/')[3:]
                if parts==['catalog']:return self.send(fleet.snapshot())
                if parts==['recovery']:return self.send({'project':fleet.recover()})
                if len(parts)==2 and parts[0] in ('asset','variant','thumb','job'):
                    p=fleet.object_path(*parts);return self.send(p.read_bytes(),{'asset':'model/gltf-binary','variant':'model/gltf-binary','thumb':'image/png','job':'application/zip'}[parts[0]])
                return self.send({'error':'Not found'},status=404)
            except (ValueError,OSError,KeyError) as e:return self.send({'error':str(e)},status=400)
        if self.path.startswith('/api/jobs'):
            try:
                parts=self.path.split('/')[3:]
                if not parts:return self.send(self.server.jobs.list())
                if len(parts)==1:return self.send(self.server.jobs.status(parts[0]))
                if len(parts)==2 and parts[1]=='result':return self.send(self.server.jobs.result(parts[0]))
                if len(parts)==2 and parts[1]=='download':return self.send(self.server.jobs.download(parts[0]),'model/gltf-binary')
                return self.send({'error':'Not found'},status=404)
            except (ValueError,OSError) as e:return self.send({'error':str(e)},status=400)
        if self.path=='/api/workspace/preferences': return self.send(self.server.workspace.preferences())
        if self.path=='/api/workspace/revisions': return self.send(self.server.workspace.list())
        if self.path.startswith('/api/workspace/thumb/'):
            try:return self.send(self.server.workspace.thumbnail(self.path.rsplit('/',1)[-1]),'image/png')
            except (ValueError,OSError) as e:return self.send({'error':str(e)},status=404)
        if self.path.startswith('/api/workspace/revision/'):
            try:return self.send(self.server.workspace.load(self.path.rsplit('/',1)[-1]))
            except (ValueError,OSError,KeyError) as e:return self.send({'error':str(e)},status=400)
        if self.path=='/api/config': return self.send({'palettes':PALETTES,'patterns':PATTERNS,'defaults':{**DEFAULT,**LAB_DEFAULT},'zones':ZONES,'modes':MODES,'signatures':SIGNATURES,'paletteGroups':GROUPS,'families':FAMILIES,'finishes':['Original','Matte','Gloss',*FINISHES],'blends':BLENDS,'insignia':INSIGNIA})
        if self.path=='/api/library':
            with self.server.lock:
                try:return self.send(json.loads(LIBRARY.read_text(encoding='utf-8')))
                except (OSError,ValueError):return self.send({'custom':[],'favorites':[]})
        paths={'/release.css':'release.css','/release.js':'release.js','/welcome.html':'welcome.html','/manual.html':'manual.html','/sample_previews.png':'sample_previews.png','/production.html':'production.html','/production.js':'production.js','/production.css':'production.css','/workspace.css':'workspace.css','/graphics.html':'graphics.html','/graphics.js':'graphics.js','/graphics.css':'graphics.css','/fleet.html':'fleet.html','/fleet.js':'fleet.js','/fleet.css':'fleet.css','/':'index.html','/app.js':'app.js','/viewer.js':'viewer.js','/style.css':'style.css','/camo-designer.css':'camo-designer.css','/camo-sample.js':'camo-sample.js'}
        path=urlsplit(self.path).path
        if path not in paths: return self.send({'error':'Not found'},status=404)
        p=ROOT/paths[path]; return self.send(p.read_bytes(),mimetypes.guess_type(p)[0] or 'application/octet-stream')
    def do_POST(self):
        if not self.allowed(): return self.send({'error':'Invalid origin'},status=403)
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=MAX: raise ValueError('Request must be smaller than 256 MB')
            typ=self.headers.get_content_type()
            if self.path.startswith('/api/release/'):
                action=urlsplit(self.path).path.rsplit('/',1)[-1];raw=self.rfile.read(size)
                if action=='quality':return self.send(quality_report(raw))
                if action=='archive-inspect':return self.send(inspect_archive(raw))
                if action=='archive-restore':
                    expected=parse_qs(urlsplit(self.path).query).get('sha256',[''])[0]
                    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('Inspect this exact archive first')
                    dest=self.server.workspace.root.parent/'restored'/uid()
                    return self.send(inspect_archive(raw,dest))
                if action=='schedule':return self.send(self.server.release.configure(json.loads(raw)['hours']))
                if action=='theme':return self.send(self.server.release.theme(json.loads(raw)['theme']))
                raise ValueError('Unknown release operation')
            if self.path.startswith('/api/production/'):
                if typ!='application/json':raise ValueError('Expected JSON')
                req=json.loads(self.rfile.read(size));action=self.path.rsplit('/',1)[-1];p=Production(self.server.fleet_store(),self.server.workspace)
                if action=='submit':return self.send(p.submit(req))
                if action=='camera-preview':
                    from .rendering import Preview
                    from .production import profile
                    opts=profile(req);ident=req['asset'];snap=p.f.snapshot();rec=snap['assets'].get(ident) or snap['variants'].get(ident)
                    if rec is None:raise ValueError('Unknown aircraft')
                    raw=p.f.object_path('variant',ident).read_bytes() if 'asset' in rec else p.f.source(ident)
                    if 'asset' in rec and hashlib.sha256(raw).hexdigest()!=rec['sha256']:raise ValueError('Variant checksum mismatch')
                    parent=snap['assets'].get(rec.get('asset'),rec)
                    return self.send({'png':b64(png(Preview(GLB(raw)).render(opts['angles'][0],320,parent.get('forward','+Z'),opts['environment'])))})
                if action=='cancel':return self.send(p.f.cancel(req['id']))
                if action=='restart':
                    j=p.f.snapshot()['jobs'].get(req['id'])
                    if not j or j['kind']!='production' or j['state'] not in ('interrupted','failed','cancelled'):raise ValueError('Choose an interrupted production job')
                    return self.send(p.f.resume(req['id']))
                if action=='discard-checkpoints':
                    import shutil
                    with p.f.lock:
                        ident=req['id'];j=p.f.db['jobs'].get(ident)
                        if not j or j.get('state') not in ('failed','cancelled','interrupted') or j.get('kind')!='production':raise ValueError('Choose a stopped production job')
                        import re
                        if not re.fullmatch('[a-f0-9]{32}',ident):raise ValueError('Invalid job identifier')
                        shutil.rmtree(p.f.root/'checkpoints'/ident,ignore_errors=True)
                        p.f.update(ident,done=0,message='Checkpoints removed; resume will restart from beginning')
                    return self.send(p.storage())
                if action=='clear-cache':
                    with p.f.lock:
                        if any(j['state'] in ('running','queued','cancelling') for j in p.f.db['jobs'].values()):raise ValueError('Finish fleet jobs before clearing cache')
                        for file in (p.f.root/'cache').glob('*.zip'):file.unlink()
                    return self.send(p.storage())
                if action=='capture':
                    # Capture complete current layer stack supplied by the editor, keyed to its exact source.
                    return self.send(p.change('save-livery',req))
                return self.send(p.change(action,req))
            if self.path.startswith('/api/assist/'):
                if typ!='application/json':raise ValueError('Expected JSON')
                req=json.loads(self.rfile.read(size));action=self.path.rsplit('/',1)[-1]
                if action=='designs':return self.send(assist.designs(req.get('seed',42),req.get('style','All')))
                if action=='profiles':return self.send(self.server.assist_profiles.list())
                with self.server.lock:g=self.server.model;digest=self.server.digest
                if g is None or req.get('sha256')!=digest:raise ValueError('Import the source GLB again')
                report=assist.inspect(g,req.get('forward'))
                if action=='analyze':return self.send(report)
                if action=='highlight':return self.send({'png':b64(assist.highlight(g,assist.select(report,req['chosen']),report['forward']))})
                if action=='diagnostics':return self.send(assist.diagnostics(g,report,req['chosen']))
                if action=='faction-save':
                    from .engine import settings
                    fleet=self.server.fleet_store();record=fleet.snapshot()['factions'].get(req['faction'])
                    if record is None:raise ValueError('Unknown faction')
                    record['camouflage']=settings({**req['settings'],'resolution':req['resolution']});return self.send(fleet.put('factions',record))
                if action=='profile-save':
                    assist.plan(g,report,req);return self.send(self.server.assist_profiles.save(digest,req.get('name','Aircraft profile'),req))
                if action in ('plan','preview','fleet-preview'):
                    plan=assist.plan(g,report,req)
                    if action=='plan':return self.send(plan)
                    if action=='preview':
                        result=assist.preview(g,plan['layers'],report['forward']);result['png']=b64(result['png']);return self.send({**plan,**result})
                    fleet=self.server.fleet_store();ids=req.get('assets',[])
                    if not 1<=len(ids)<=4:raise ValueError('Choose 1–4 catalog aircraft')
                    from .rendering import sheet
                    entries=[];reports=[]
                    for ident in ids:
                        data=fleet.source(ident);other=GLB(data);r=assist.inspect(other);chosen=[list(assist.key(row)) for row in r['surfaces'] if row['suggested']];name=fleet.snapshot()['assets'][ident]['name']
                        try:
                            p=assist.plan(other,r,{**req,'chosen':chosen,'markings':False,'zone':'All','projection':'UV'});v=assist.preview(other,p['layers'],r['forward']);im=Image.open(io.BytesIO(v['png']));entries.append((name,im,'512px draft · review targets'));reports.append({'name':name,'seconds':v['seconds']})
                        except ValueError as e:reports.append({'name':name,'error':str(e)})
                    if not entries:raise ValueError('No catalog aircraft could be previewed; review their paintable surfaces')
                    return self.send({'png':b64(png(sheet(entries,'Multi-aircraft livery draft'))),'reports':reports})
                return self.send({'error':'Not found'},status=404)
            if self.path.startswith('/api/jobs/'):
                if typ!='application/json':raise ValueError('Expected JSON')
                req=json.loads(self.rfile.read(size));action=self.path.rsplit('/',1)[-1]
                if action=='cancel':return self.send(self.server.jobs.cancel(req['id']))
                if action=='dismiss':self.server.jobs.dismiss(req['id']);return self.send({'ok':True})
                if action=='submit':
                    with self.server.lock:
                        g=self.server.model;digest=self.server.digest
                    if g is None or req.get('sha256')!=digest:raise ValueError('Import the source GLB again')
                    check=preflight(g,req['layers'])
                    if check['errors']:raise ValueError('; '.join(check['errors']))
                    return self.send(self.server.jobs.submit(g,req['layers'],decode_image,req.get('name','Aircraft'),req.get('includePreviews',True)))
                return self.send({'error':'Not found'},status=404)
            if self.path.startswith('/api/workspace/'):
                if typ!='application/json':raise ValueError('Expected JSON')
                req=json.loads(self.rfile.read(size));action=self.path.rsplit('/',1)[-1]
                if action=='preferences':return self.send(self.server.workspace.preferences(req))
                if action=='weather-preview':
                    from .markings import weather
                    n=96 if req.get('size')==96 else 384
                    im=generate((n,n),req['settings'],decode_image(req.get('imported'))).convert('RGBA')
                    return self.send({'png':b64(png(weather(im,im,{**req.get('wear',{}),'seed':req['settings'].get('seed',42)})))})
                if action=='validate':
                    g=GLB(base64.b64decode(req['glb'],validate=True))
                    with self.server.lock:source=self.server.model if req.get('sha256')==self.server.digest else None
                    if req.get('sha256') and source is None:raise ValueError('Import the source GLB again')
                    return self.send({**validate_export(g,source),'qualityAssurance':quality_report(base64.b64decode(req['glb'],validate=True))})
                with self.server.lock:
                    g=self.server.model;raw=self.server.raw_source;digest=self.server.digest
                if g is None or req.get('sha256')!=digest:raise ValueError('Import the source GLB again')
                if action=='analyze':return self.send(analyze(g))
                if action=='highlight':return self.send({'png':b64(highlight(g,int(req['material']),req['meshes'],req.get('forward','+Z')))})
                if action=='anchor':return self.send(place_anchor(Scene(g),int(req['material']),req['meshes'],req.get('forward','+Z'),req['anchor']))
                if action=='preflight':return self.send(preflight(g,req['layers'],int(req.get('resolution',0))))
                if action=='save':return self.send(self.server.workspace.save(raw,digest,req['name'],req['layers'],req.get('thumbnail'),req.get('thumbnailKind')))
                return self.send({'error':'Not found'},status=404)
            if self.path.startswith('/api/graphics/'):
                action=urlsplit(self.path).path.split('/')[-1]; data=self.rfile.read(size)
                if len(data)!=size:raise ValueError('Incomplete upload')
                if action=='import' and typ=='application/octet-stream':return self.send(self.server.graphics.put(data))
                if typ!='application/json':raise ValueError('Expected JSON')
                result,mime=self.server.graphics.action(action,json.loads(data),decode_image)
                return self.send(result,mime or 'application/json')
            if self.path.startswith('/api/fleet/'):
                fleet=self.server.fleet_store();url=urlsplit(self.path);action=url.path.split('/')[-1];data=self.rfile.read(size)
                if len(data)!=size:raise ValueError('Incomplete upload')
                q=parse_qs(url.query)
                if action in ('import','variant'):
                    if typ!='application/octet-stream':raise ValueError('Expected GLB bytes')
                    name=q.get('name',['aircraft.glb'])[0]
                    return self.send(fleet.import_asset(data,name,q.get('category',['Unclassified'])[0]) if action=='import' else fleet.save_variant(q['asset'][0],data,name))
                if typ!='application/json':raise ValueError('Expected JSON')
                req=json.loads(data)
                if action=='put':return self.send(fleet.put(req['collection'],req['record']))
                if action=='delete-variant':fleet.delete_variant(req['id']);return self.send({'deleted':True})
                if action=='submit':return self.send(fleet.submit(req))
                if action=='cancel':return self.send(fleet.cancel(req['id']))
                if action=='recovery':return self.send(fleet.recover(req))
                return self.send({'error':'Not found'},status=404)
            if (self.path,typ) not in (('/api/import','application/octet-stream'),('/api/paint','application/json'),('/api/bake','application/json'),('/api/pick','application/json'),('/api/pick-many','application/json'),('/api/repack','application/json'),('/api/pattern','application/json'),('/api/sheet','application/json'),('/api/batch','application/json'),('/api/library','application/json'),('/api/marking','application/json'),('/api/decal-pick','application/json')): return self.send({'error':'Unsupported request'},status=415)
            data=self.rfile.read(size)
            if len(data)!=size: raise ValueError('Incomplete upload')
            if self.path=='/api/import':
                glb=GLB(data); info=glb.info(); digest=hashlib.sha256(data).hexdigest()
                with self.server.lock: self.server.model=glb; self.server.digest=digest; self.server.scene=None; self.server.raw_source=data
                return self.send({**info,'sha256':digest})
            request=json.loads(data)
            if self.path=='/api/library':
                if size>32*1024*1024 or not isinstance(request.get('custom'),list) or not isinstance(request.get('favorites'),list) or len(request['custom'])>200 or len(request['favorites'])>500 or not isinstance(request.get('profiles',[]),list) or len(request.get('profiles',[]))>100:raise ValueError('Invalid or oversized library')
                with self.server.lock:
                    LIBRARY.parent.mkdir(parents=True,exist_ok=True);tmp=LIBRARY.with_suffix('.tmp');tmp.write_text(json.dumps(request),encoding='utf-8');tmp.replace(LIBRARY)
                return self.send({'saved':True})
            if self.path=='/api/marking':return self.send({'png':b64(png(artwork(request)))})
            if self.path=='/api/pattern':
                size=int(request.get('size',192))
                if not 32<=size<=1024:raise ValueError('Preview size 32–1024')
                return self.send({'png':b64(self.server.preview_cache.get(request,lambda:png(generate((size,size),request['settings'],decode_image(request.get('imported'))))))})
            if self.path=='/api/sheet':
                entries=request['entries']
                if not 1<=len(entries)<=60:raise ValueError('Contact sheet supports 1–60 entries')
                return self.send({'png':b64(png(contact_sheet(entries,decode_image=decode_image)))})
            with self.server.lock:
                glb=self.server.model; digest=self.server.digest
                if glb is None or request.get('sha256')!=digest: raise ValueError('Import the source GLB again')
                if self.path=='/api/repack':
                    method=chart_repack if request.get('method')=='charts' else repack
                    output,report=method(glb,int(request['material']),request['meshes'],int(request.get('resolution',2048)))
                    return self.send({'glb':b64(output),'report':report})
                if self.path=='/api/batch':
                    if self.server.scene is None and any(l.get('mode','UV')!='UV' or l.get('zone','All')!='All' for l in request['layers']):self.server.scene=Scene(glb)
                    return self.send({'zip':b64(batch(glb,request['layers'],request['variants'],decode_image,self.server.scene))})
                if self.path=='/api/pick-many':
                    if self.server.scene is None:self.server.scene=Scene(glb)
                    rays=request['rays']
                    if not 1<=len(rays)<=64:raise ValueError('1–64 rays allowed')
                    return self.send({'points':[self.server.scene.pick(r['origin'],r['direction'],int(request['material']),request['meshes']) for r in rays]})
                if self.path=='/api/decal-pick':
                    if self.server.scene is None:self.server.scene=Scene(glb)
                    return self.send({'hit':self.server.scene.pick(request['origin'],request['direction'],int(request['material']),request['meshes'],detail=True)})
                if self.path=='/api/pick':
                    if self.server.scene is None:self.server.scene=Scene(glb)
                    point=self.server.scene.pick(request['origin'],request['direction'],int(request['material']),request['meshes'])
                    return self.send({'point':point})
                if self.path=='/api/bake':
                    layers=request['layers']
                    if any(l.get('enabled',True) and (l.get('mode','UV')!='UV' or l.get('zone','All')!='All') for l in layers) and self.server.scene is None:self.server.scene=Scene(glb)
                    output,previews,reports=bake(glb,layers,decode_image,self.server.scene)
                    return self.send({'glb':b64(output),'texture':b64(previews[-1][0]),'pattern':b64(previews[-1][1]),'previews':[{'texture':b64(t),'pattern':b64(p)} for t,p in previews],'reports':reports})
                output,texture,pattern=glb.paint(int(request['material']),request['settings'],request.get('meshes'),decode_image(request.get('imported')),decode_image(request.get('mask')))
            return self.send({'glb':b64(output),'texture':b64(texture),'pattern':b64(pattern)})
        except (ValueError,KeyError,IndexError,TypeError,OSError,OverflowError) as e: return self.send({'error':str(e)},status=400)
        except Exception as e: return self.send({'error':f'Processing failed: {e}'},status=500)
