"""Bounded local snapshot bake queue; cooperative cancellation, disk-backed results."""
import base64, copy, json, threading, uuid, time, tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from .advanced import bake
from .engine import GLB
from .workspace import validate_export

class Cancelled(Exception): pass

class BakeQueue:
    def __init__(self, root=None, runner=bake):
        self.temp=tempfile.TemporaryDirectory(prefix='rebel-bakes-') if root is None else None
        self.root=Path(root or self.temp.name); self.root.mkdir(parents=True,exist_ok=True)
        self.runner=runner; self.lock=threading.RLock(); self.jobs={}; self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='rebel-bake'); self.closed=False
    def _prune(self):
        terminal=[(k,v) for k,v in self.jobs.items() if v['state'] in ('done','failed','cancelled')]
        for k,v in terminal:
            if time.time()-v['updated']>3600:
                self.jobs.pop(k); (self.root/(k+'.json')).unlink(missing_ok=True);(self.root/(k+'.glb')).unlink(missing_ok=True)
        # Never evict a live job, and retain recent completed jobs for download.
        if len(self.jobs)>=12: raise ValueError('Job history full; dismiss completed jobs before submitting more.')
    def submit(self, model, layers, decoder, name='Aircraft', include_previews=True, runner=None):
        with self.lock:
            if self.closed: raise ValueError('Bake queue is closed')
            self._prune()
            if sum(v['state'] in ('queued','running','cancelling') for v in self.jobs.values())>=3: raise ValueError('Bake queue full (three jobs). Cancel or finish a job first.')
            k=uuid.uuid4().hex; self.jobs[k]={'id':k,'name':str(name)[:180],'state':'queued','stage':'Queued','progress':0,'updated':time.time(),'cancel':threading.Event()}
            self.pool.submit(self._run,k,model,copy.deepcopy(layers),decoder,bool(include_previews),runner)
            return self.status(k)
    def _run(self,k,model,layers,decoder,include_previews,runner=None):
        def update(stage,progress):
            with self.lock:
                j=self.jobs[k]
                if j['cancel'].is_set(): raise Cancelled()
                j.update(state='running',stage=stage,progress=progress,updated=time.time())
        def enc(b):return base64.b64encode(b).decode('ascii')
        path=self.root/(k+'.json');glbpath=self.root/(k+'.glb')
        try:
            update('Preparing paint targets',2)
            output,previews,reports=(runner or self.runner)(model,layers,decoder,progress=update)
            update('Validating GLB',92); validation=validate_export(GLB(output),model)
            update('Writing result',97)
            if include_previews:
                result={'glb':enc(output),'texture':enc(previews[-1][0]),'pattern':enc(previews[-1][1]),'previews':[{'texture':enc(t),'pattern':enc(p)} for t,p in previews],'reports':reports,'validation':validation}
                with path.open('w',encoding='utf-8') as f:json.dump(result,f,separators=(',',':'))
            else:
                glbpath.write_bytes(output)
                with path.open('w',encoding='utf-8') as f:json.dump({'reports':reports,'validation':validation},f,separators=(',',':'))
            with self.lock:
                if sum(p.stat().st_size for p in self.root.iterdir() if p.suffix in ('.json','.glb'))>768*1024**2:raise ValueError('Job result storage is full. Dismiss completed exports or lower resolution.')
                if self.jobs[k]['cancel'].is_set():raise Cancelled()
                self.jobs[k].update(state='done',stage='Ready to download',progress=100,updated=time.time())
        except Exception as e:
            path.unlink(missing_ok=True);glbpath.unlink(missing_ok=True)
            with self.lock:
                cancelled=isinstance(e,Cancelled) or self.jobs[k]['cancel'].is_set()
                self.jobs[k].update(state='cancelled' if cancelled else 'failed',stage='Cancelled' if cancelled else 'Failed',error='' if cancelled else str(e),updated=time.time())
    def status(self,k):
        with self.lock:
            if k not in self.jobs:raise ValueError('Job not found')
            return {a:b for a,b in self.jobs[k].items() if a!='cancel'}
    def list(self):
        with self.lock:return [self.status(k) for k in reversed(self.jobs)]
    def cancel(self,k):
        with self.lock:
            j=self.jobs.get(k)
            if j is None:raise ValueError('Job not found')
            if j['state'] in ('queued','running','cancelling'):
                j['cancel'].set();j.update(state='cancelling',stage='Cancellation requested',updated=time.time())
            return self.status(k)
    def result(self,k):
        with self.lock:
            if self.status(k)['state']!='done':raise ValueError('Job is not complete')
            return (self.root/(k+'.json')).read_bytes()
    def download(self,k):
        with self.lock:
            if self.status(k)['state']!='done':raise ValueError('Job is not complete')
            p=self.root/(k+'.glb')
            if p.exists():return p.read_bytes()
            return base64.b64decode(json.loads(self.result(k))['glb'])
    def dismiss(self,k):
        with self.lock:
            if self.status(k)['state'] not in ('done','failed','cancelled'):raise ValueError('Cancel and wait for the job first')
            self.jobs.pop(k);(self.root/(k+'.json')).unlink(missing_ok=True);(self.root/(k+'.glb')).unlink(missing_ok=True)
    def close(self):
        with self.lock:
            self.closed=True
            for j in self.jobs.values():j['cancel'].set()
        self.pool.shutdown(wait=True)
        if self.temp:self.temp.cleanup()
