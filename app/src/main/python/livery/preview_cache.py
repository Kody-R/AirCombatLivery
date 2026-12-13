"""Versioned, bounded persistent PNG cache. Cache failure never breaks previewing."""
import hashlib,json,os,threading
from pathlib import Path
from . import __version__
from .fleet import atomic
class PreviewCache:
    def __init__(self,root=None,limit=64*1024**2):
        self.root=Path(root or os.environ.get('REBEL_PREVIEW_CACHE',str(Path.home()/'.rebel_livery_studio'/'preview-cache')));self.limit=limit;self.lock=threading.RLock();self.hits=0;self.misses=0
    def get(self,request,generate):
        key=hashlib.sha256(json.dumps([__version__,request],sort_keys=True,separators=(',',':')).encode()).hexdigest();p=self.root/(key+'.png')
        with self.lock:
            try:
                data=p.read_bytes();os.utime(p,None);self.hits+=1;return data
            except OSError:self.misses+=1
        data=generate()
        with self.lock:
            try:
                if len(data)<=self.limit:
                    self.root.mkdir(parents=True,exist_ok=True);atomic(p,data)
                    files=sorted(((f.stat().st_mtime,f.stat().st_size,f) for f in self.root.glob('*.png')),key=lambda v:v[0]);total=sum(v[1] for v in files)
                    for _,n,f in files:
                        if total<=self.limit:break
                        f.unlink(missing_ok=True);total-=n
            except OSError:pass
        return data
