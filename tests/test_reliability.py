import base64, hashlib, io, json, threading, time, urllib.request
from pathlib import Path
import pytest
from PIL import Image
from livery.jobs import BakeQueue
from livery.preview_cache import PreviewCache
from livery.advanced import bake, Scene
from livery.engine import GLB, encode, png
from livery.workspace import Workspace
from livery.server import Server
from test_advanced import fixture, layer

def wait(q,j,states=('done','failed','cancelled')):
    end=time.monotonic()+15
    while time.monotonic()<end:
        s=q.status(j)
        if s['state'] in states:return s
        time.sleep(.01)
    pytest.fail('Job did not reach expected state: '+str(q.status(j)))

def raw(g):return encode(g.doc,g.binary,g.other)

def test_queue_snapshot_isolation(tmp_path):
    gate=threading.Event();started=threading.Event()
    def delayed(g,l,d,progress):
        started.set();assert gate.wait(5);return bake(g,l,d,progress=progress)
    q=BakeQueue(tmp_path,runner=delayed)
    try:
        g=fixture();l=layer('#112233');before=raw(g);job=q.submit(g,[l],lambda _:None)['id'];assert started.wait(5);l['settings']['colors'][0]='#abcdef';gate.set();assert wait(q,job)['state']=='done';result=json.loads(q.result(job));assert result['validation']['valid'];assert Image.open(io.BytesIO(base64.b64decode(result['texture']))).getpixel((8,8))[:3]==(17,34,51);assert raw(g)==before;q.dismiss(job);assert not list(tmp_path.glob('*.json'))
    finally:gate.set();q.close()

def test_running_and_queued_cancel(tmp_path):
    gate=threading.Event();started=threading.Event();calls=[]
    def delayed(g,l,d,progress):
        calls.append(1);started.set();assert gate.wait(5);progress('checkpoint',50);return bake(g,l,d,progress=progress)
    q=BakeQueue(tmp_path,runner=delayed)
    try:
        g=fixture();l=[layer('#aabbcc')];a=q.submit(g,l,lambda _:None)['id'];assert started.wait(5);b=q.submit(g,l,lambda _:None)['id'];c=q.submit(g,l,lambda _:None)['id'];
        with pytest.raises(ValueError,match='queue full'):q.submit(g,l,lambda _:None)
        assert q.cancel(b)['state']=='cancelling';q.cancel(a);gate.set();assert wait(q,a)['state']=='cancelled';assert wait(q,b)['state']=='cancelled';assert wait(q,c)['state']=='done';assert len(calls)==2
        with pytest.raises(ValueError):q.result(a)
    finally:gate.set();q.close()

def test_job_failure_and_dismiss(tmp_path):
    def bad(*a,**k):raise ValueError('bad input')
    q=BakeQueue(tmp_path,runner=bad)
    try:
        j=q.submit(fixture(),[layer('#111111')],lambda _:None)['id'];s=wait(q,j);assert s['state']=='failed' and s['error']=='bad input';q.dismiss(j);assert not q.list()
    finally:q.close()

def test_cancel_inside_raster():
    seen=[]
    def stop(stage,p):
        seen.append(stage)
        if stage=='Rasterizing UV coverage':raise RuntimeError('stop')
    with pytest.raises(RuntimeError,match='stop'):bake(fixture(),[layer('#111111')],progress=stop)
    assert 'Rasterizing UV coverage' in seen

def test_cache_persistence_and_eviction(tmp_path):
    c=PreviewCache(tmp_path,limit=10);count=[]
    def gen():count.append(1);return b'123456'
    assert c.get({'size':96,'settings':{'seed':1}},gen)==b'123456';assert PreviewCache(tmp_path,10).get({'settings':{'seed':1},'size':96},gen)==b'123456';assert len(count)==1
    c.get({'size':128},gen);assert sum(p.stat().st_size for p in tmp_path.glob('*.png'))<=10
    assert c.get({'size':192},lambda:b'012345678901')==b'012345678901';assert sum(p.stat().st_size for p in tmp_path.glob('*.png'))<=10

def test_revision_thumb_update_and_layout(tmp_path):
    w=Workspace(tmp_path);g=raw(fixture());d=hashlib.sha256(g).hexdigest();l=[layer('#111111')];r=w.save(g,d,'A.glb',l);assert not w.list()[0].get('thumbnail');im='data:image/png;base64,'+base64.b64encode(png(Image.new('RGB',(240,160),'red'))).decode();assert w.save(g,d,'A.glb',l,im)['id']==r['id'];assert w.list()[0]['thumbnailKind']=='Applied';assert Image.open(io.BytesIO(w.thumbnail(r['id']))).size==(240,160)
    for i in range(21):w.save(g,d,'A.glb',[layer('#%06x'%i)])
    assert not (tmp_path/(r['id']+'.png')).exists();p=w.preferences();p['layout']={'weatherStudio':[700,500],'../bad':[900,600]};w.preferences(p);assert Workspace(tmp_path).preferences()['layout']=={'weatherStudio':[700,500]}

def test_info_shared_image_decoded_once():
    g=fixture();orig=g.image;seen=[]
    def read(i):seen.append(i);return orig(i)
    g.image=read;g.info();assert seen==[0]

def test_http_snapshot_export_survives_next_import(tmp_path,monkeypatch):
    monkeypatch.setenv('REBEL_WORKSPACE_PATH',str(tmp_path/'workspace'));monkeypatch.setenv('REBEL_PREVIEW_CACHE',str(tmp_path/'cache'));s=Server();threading.Thread(target=s.serve_forever,daemon=True).start();gate=threading.Event();started=threading.Event()
    def delayed(g,l,d,progress):started.set();assert gate.wait(5);return bake(g,l,d,progress=progress)
    s.jobs.runner=delayed
    def call(path,body=None):
        typ='application/octet-stream' if isinstance(body,bytes) else 'application/json';data=body if isinstance(body,bytes) else json.dumps(body).encode() if body is not None else None
        with urllib.request.urlopen(urllib.request.Request(s.url+path,data=data,headers={'Content-Type':typ}),timeout=10) as r:return json.loads(r.read())
    try:
        g=fixture();a=call('api/import',raw(g));l=[layer('#bbccdd')];j=call('api/jobs/submit',{'sha256':a['sha256'],'layers':l})['id'];assert started.wait(5);g2=fixture();g2.doc['nodes'][0]['translation']=[1,2,3];b=call('api/import',raw(g2));assert a['sha256']!=b['sha256'];assert call('api/jobs/'+j)['state']=='running';gate.set();assert wait(s.jobs,j)['state']=='done';r=call('api/jobs/'+j+'/result');assert GLB(base64.b64decode(r['glb'])).doc['nodes']==g.doc['nodes'];assert call('api/jobs/dismiss',{'id':j})['ok'];assert not call('api/jobs');req={'size':96,'settings':l[0]['settings']};assert call('api/pattern',req)==call('api/pattern',req);assert s.preview_cache.hits==1
    finally:gate.set();s.shutdown();s.server_close()

def test_binary_only_background_job(tmp_path):
    q=BakeQueue(tmp_path)
    try:
        g=fixture();j=q.submit(g,[layer('#123456')],lambda _:None,include_previews=False)['id'];assert wait(q,j)['state']=='done';meta=json.loads(q.result(j));assert meta['validation']['valid'] and 'glb' not in meta and 'previews' not in meta;assert GLB(q.download(j)).doc['nodes']==g.doc['nodes'];q.dismiss(j);assert not list(tmp_path.iterdir())
    finally:q.close()
