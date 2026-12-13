"""Release QA, non-destructive archive restoration and scheduled backup helpers."""
import hashlib, io, json, os, re, shutil, stat, subprocess, tempfile, threading, time, zipfile
from pathlib import Path, PurePosixPath
from .engine import GLB
from .fleet import atomic, uid
from . import __version__

def quality_report(raw):
    errors=[]; warnings=[]
    try:
        g=GLB(raw); d=g.doc
        def ref(kind,i,label):
            if type(i) is not int or not 0<=i<len(d.get(kind,[])):errors.append(f'{label}: invalid {kind} reference {i}');return False
            return True
        if d.get('asset',{}).get('version')!='2.0':errors.append('Expected glTF 2.0')
        for n,v in enumerate(d.get('bufferViews',[])):
            if v.get('buffer')!=0 or v.get('byteOffset',0)<0 or v.get('byteLength',0)<=0 or v.get('byteOffset',0)+v.get('byteLength',0)>len(g.binary):errors.append(f'Buffer view {n}: out of range')
        for n,a in enumerate(d.get('accessors',[])):
            label=f'Accessor {n}';c={5120:1,5121:1,5122:2,5123:2,5125:4,5126:4}.get(a.get('componentType'));t=a.get('type');k={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT2':4,'MAT3':9,'MAT4':16}.get(t);count=a.get('count',0)
            if not c or not k or type(count) is not int or count<1:errors.append(label+': invalid format/count');continue
            if 'bufferView' in a and ref('bufferViews',a['bufferView'],label):
                v=d['bufferViews'][a['bufferView']];offset=a.get('byteOffset',0);element=c*k
                if t.startswith('MAT'):dim=int(t[-1]);element=((dim*c+3)//4*4)*dim
                stride=v.get('byteStride',element)
                if offset<0 or (offset+v.get('byteOffset',0))%c or stride<element or offset+(count-1)*stride+element>v['byteLength']:errors.append(label+': invalid byte range/alignment')
            if 'sparse' in a:
                warnings.append(label+': sparse values require external validator')
                for key in ('indices','values'):ref('bufferViews',a['sparse'].get(key,{}).get('bufferView'),label+' sparse '+key)
        for n,m in enumerate(d.get('meshes',[])):
            for p in m.get('primitives',[]):
                label=f'Mesh {n}';attrs=p.get('attributes',{})
                if 'POSITION' not in attrs:errors.append(label+': missing POSITION')
                for name,i in attrs.items():ref('accessors',i,label+' '+name)
                for key,kind in [('indices','accessors'),('material','materials')]:
                    if key in p:ref(kind,p[key],label)
        for n,node in enumerate(d.get('nodes',[])):
            if 'mesh' in node:ref('meshes',node['mesh'],f'Node {n}')
            for i in node.get('children',[]):ref('nodes',i,f'Node {n}')
        for n,tex in enumerate(d.get('textures',[])):
            if 'source' in tex:ref('images',tex['source'],f'Texture {n}')
            if 'sampler' in tex:ref('samplers',tex['sampler'],f'Texture {n}')
        for n,im in enumerate(d.get('images',[])):
            if 'bufferView' in im:ref('bufferViews',im['bufferView'],f'Image {n}')
            if im.get('uri','').startswith('data:') or im.get('mimeType') in ('image/png','image/jpeg','image/webp'):
                try:g.image(n).load()
                except Exception:errors.append(f'Image {n}: decode failed')
            elif 'uri' in im:warnings.append(f'Image {n}: external reference')
        if d.get('extensionsUsed'):warnings.append('Extension semantics require external validator')
    except Exception as e:errors.append(str(e))
    result={'valid':not errors,'errors':errors,'warnings':warnings,'scope':'Local structural checks; not full glTF conformance','sha256':hashlib.sha256(raw).hexdigest(),'external':None}
    validator=os.environ.get('REBEL_GLTF_VALIDATOR')
    if validator:
        try:
            with tempfile.TemporaryDirectory() as tmp:
                p=Path(tmp)/'model.glb';p.write_bytes(raw);report=p.with_suffix('.glb.report.json')
                run=subprocess.run([validator,'-o',str(report),str(p)],capture_output=True,text=True,timeout=90)
                # Official Khronos CLI writes model.glb.report.json by default; support explicit output or stdout JSON.
                info=json.loads(report.read_text() if report.exists() else run.stdout);result['external']=info;result['valid']=result['valid'] and info.get('issues',{}).get('numErrors',1)==0
        except Exception as e:result['warnings'].append('External validator failed: '+str(e))
    return result

def archive_members(z):
    seen=set();total=0;members=[]
    for x in z.infolist():
        n=x.filename;p=PurePosixPath(n)
        if x.is_dir():continue
        if n in seen or '\\' in n or ':' in n or p.is_absolute() or '..' in p.parts or str(p)!=n or stat.S_ISLNK(x.external_attr>>16):raise ValueError('Unsafe or duplicate archive path')
        seen.add(n);total+=x.file_size
        if len(seen)>20000 or total>8*1024**3:raise ValueError('Archive exceeds safety limits')
        if n=='RESTORE.txt':continue
        if not (n=='library.json' or n in ('fleet/catalog.json','fleet/production.json','fleet/recovery.json') or (len(p.parts)==3 and p.parts[0]=='fleet' and p.parts[1] in ('originals','variants','thumbs') and p.suffix in ('.glb','.png')) or (p.parts[0]=='workspace' and p.suffix in ('.json','.glb','.png','.livery'))):raise ValueError('Unexpected backup member: '+n)
        members.append(x)
    if 'fleet/catalog.json' not in seen:raise ValueError('Missing aircraft catalog')
    return members,total

def inspect_archive(raw, destination=None):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        members,total=archive_members(z);catalog=json.loads(z.read('fleet/catalog.json'))
        for kind,folder in [('assets','originals'),('variants','variants')]:
            for i,r in catalog.get(kind,{}).items():
                if not re.fullmatch('[a-f0-9]{32,64}',i):raise ValueError('Invalid aircraft ID')
                path=f'fleet/{folder}/{i}.glb';expected=i if kind=='assets' else r['sha256']
                with z.open(path) as f:
                    h=hashlib.sha256()
                    for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
                if h.hexdigest()!=expected:raise ValueError('Aircraft checksum mismatch: '+i)
        result={'files':len(members),'bytes':total,'aircraft':len(catalog.get('assets',{})),'variants':len(catalog.get('variants',{})),'sha256':hashlib.sha256(raw).hexdigest()}
        if destination:
            dest=Path(destination);dest.mkdir(parents=True,exist_ok=False)
            try:
                for x in members:
                    target=dest/x.filename;target.parent.mkdir(parents=True,exist_ok=True)
                    with z.open(x) as src,target.open('xb') as dst:shutil.copyfileobj(src,dst,1024*1024)
                result['restoredTo']=str(dest)
            except Exception:shutil.rmtree(dest,ignore_errors=True);raise
        return result

class Release:
    def __init__(self,server):self.server=server;self.stop=threading.Event();self.lock=threading.RLock();self.path=server.workspace.root/'release.json';self.thread=threading.Thread(target=self.loop,daemon=True);self.thread.start()
    def state(self):
        with self.lock:
            return {'backupHours':0,'lastBackup':0,'theme':'dark',**(json.loads(self.path.read_text()) if self.path.exists() else {}),'version':__version__,'channel':'source release candidate'}
    def configure(self,hours):
        if hours not in (0,24,168):raise ValueError('Choose off, daily, or weekly')
        with self.lock:
            s=self.state();s['backupHours']=hours;self.path.parent.mkdir(parents=True,exist_ok=True);atomic(self.path,json.dumps(s).encode());return s
    def theme(self,value):
        if value not in ('dark','contrast'):raise ValueError('Invalid theme')
        with self.lock:
            s=self.state();s['theme']=value;self.path.parent.mkdir(parents=True,exist_ok=True);atomic(self.path,json.dumps(s).encode());return s
    def loop(self):
        while not self.stop.wait(30):
            try:
                s=self.state();hours=s['backupHours']
                if hours and time.time()-s['lastBackup']>=hours*3600:
                    from .production import Production
                    f=self.server.fleet_store();jobs=f.snapshot()['jobs'].values()
                    if any(j['state'] in ('queued','running','cancelling') for j in jobs):continue
                    j=Production(f,self.server.workspace).submit({'mode':'backup'})
                    # Count a scheduled attempt; completed/failed status is visible in queue.
                    with self.lock:
                        s=self.state();s.update(lastBackup=time.time(),lastBackupJob=j['id']);atomic(self.path,json.dumps(s).encode())
            except Exception as e:
                print('Scheduled backup:',e,flush=True)
    def close(self):self.stop.set();self.thread.join(timeout=2)
