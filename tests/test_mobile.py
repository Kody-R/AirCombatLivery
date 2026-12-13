import base64, hashlib, io, json, os, threading, time, urllib.request, urllib.error
from pathlib import Path
import numpy as np
import pytest
from PIL import Image
from livery.numeric import NumpyTree, padding_indices, map_coordinates
from livery.engine import PATTERNS, PALETTES, GLB, generate
from livery.catalog import SIGNATURES, FINISHES
from livery.workspace import validate_export
from mobile_server import MobileServer, device_cap, project_decode, limited_layers

ROOT=Path(__file__).resolve().parents[1]

def test_catalog_counts():
    assert (len(PATTERNS),len(PALETTES),len(SIGNATURES),len(FINISHES))==(68,78,50,15)

def test_device_caps():
    assert device_cap(4096,2000)==1024
    assert device_cap(8192,2000)==2048
    assert device_cap(8192,500)==512
    assert device_cap(8192,3000,True)==512

def test_numeric_nearest():
    from scipy.spatial import cKDTree
    rng=np.random.default_rng(85);p=rng.random((91,2));q=rng.random((33,24,2));a,b=NumpyTree(p).query(q);x,y=cKDTree(p).query(q,k=2);np.testing.assert_allclose(a,x);np.testing.assert_array_equal(b,y)

def test_numeric_interpolation():
    from scipy.ndimage import map_coordinates as reference
    rng=np.random.default_rng(3);a=rng.random((9,5),dtype=np.float32);q=rng.uniform(-5,12,(2,30,21));
    for order in (0,1):
        for mode in ('grid-wrap','constant'):
            np.testing.assert_allclose(map_coordinates(a,q,order=order,mode=mode,prefilter=False),reference(a,q,order=order,mode=mode,prefilter=False),atol=1e-6)

def test_numeric_padding():
    from scipy.ndimage import distance_transform_edt
    a=np.zeros((20,30),bool);a[4:10,5:12]=True;a[15,22]=True;pad,idx=padding_indices(a,4);dist=distance_transform_edt(~a);np.testing.assert_array_equal(pad,(dist<=4)&~a);y,x=np.nonzero(pad);assert a[idx[0,y,x],idx[1,y,x]].all();np.testing.assert_allclose(np.hypot(y-idx[0,y,x],x-idx[1,y,x]),dist[pad])

def test_pattern_signatures():
    for entry in SIGNATURES.values():assert generate((96,96),entry['settings']).size==(96,96)

class Client:
    def __init__(self,s):self.s=s
    def req(self,path,data=None,raw=False,authorized=True,headers=None):
        h={'Cookie':'rebel_session='+self.s.token} if authorized else {}
        h.update(headers or {})
        if data is not None:
            h['Content-Type']='application/octet-stream' if raw else 'application/json';data=data if raw else json.dumps(data).encode()
        with urllib.request.urlopen(urllib.request.Request(self.s.url.rstrip('/')+path,data=data,headers=h),timeout=60) as r:
            b=r.read();return json.loads(b) if r.headers.get_content_type()=='application/json' else b
    def done(self,id):
        for _ in range(300):
            j=next(j for j in self.req('/api/jobs') if j['id']==id)
            if j['state'] in ('done','cancelled','failed'):return j
            time.sleep(.1)
        raise AssertionError('Timed out')

@pytest.fixture
def server(tmp_path):
    s=MobileServer(tmp_path,ROOT/'app/src/main/assets/web',4096,2000);t=threading.Thread(target=s.serve_forever,daemon=True);t.start();yield s,Client(s);s.shutdown();s.server_close();t.join()

def test_auth_and_assets(server):
    s,c=server
    with pytest.raises(urllib.error.HTTPError) as e:c.req('/api/config',authorized=False)
    assert e.value.code==403
    with pytest.raises(urllib.error.HTTPError) as e:c.req('/api/state',headers={'Origin':'https://evil.example'})
    assert e.value.code==403
    assert b'Camouflage Designer' in c.req('/')
    assert len(c.req('/api/config')['patterns'])==68
    im=Image.open(io.BytesIO(c.req('/api/pattern',{'settings':{'pattern':'Digital'},'size':128})));assert im.size==(128,128)

def test_profile_limits(server):
    s,c=server;assert c.req('/api/profile',{'profile':'Lite'})['resolution']==512
    with pytest.raises(urllib.error.HTTPError):c.req('/api/profile',{'profile':'Performance'})
    assert c.req('/api/memory',{'availableMiB':200})['cap']==512

def test_desktop_project_checksum():
    raw=b'example';p={'version':2,'source':'data:application/octet-stream;base64,'+base64.b64encode(raw).decode(),'sha256':hashlib.sha256(raw).hexdigest(),'layers':[{}]};assert project_decode(json.dumps(p).encode())[0]==raw
    p['sha256']='bad'
    with pytest.raises(ValueError,match='checksum'):project_decode(json.dumps(p).encode())

def test_real_mobile_f22(server,tmp_path):
    path=os.environ.get('F22_TEST_GLB')
    if not path:pytest.skip('Set F22_TEST_GLB for real aircraft validation')
    s,c=server;raw=Path(path).read_bytes();digest=hashlib.sha256(raw).hexdigest();state=c.req('/api/import',raw,True,headers={'X-Aircraft-Name':'F22.glb'});assert state['sha256']==digest
    chosen=[[x['material'],x['mesh']] for x in state['analysis']['surfaces'] if x['suggested']];assert chosen==[[0,0]]
    state=c.req('/api/apply',{'sha256':digest,'chosen':chosen,'settings':{'pattern':'Digital Splinter','colors':['#999999','#555555'],'finish':'Military Matte'},'projection':'Top','zone':'All','forward':'+X','markings':False});rid=state['revision'];assert rid
    j=c.req('/api/bake',{'sha256':digest});done=c.done(j['id']);assert done['state']=='done',done
    data=c.req('/api/download/job/'+j['id']);out=GLB(data);assert validate_export(out,GLB(raw))['valid'];assert out.doc['meshes'][1:]==GLB(raw).doc['meshes'][1:];assert Path(path).read_bytes()==raw
    p=c.req('/api/download/project/'+rid);assert p['version']==2 and project_decode(json.dumps(p).encode())[0]==raw
    recovered=c.req('/api/project/import',json.dumps(p).encode(),True);assert recovered['layers']==state['layers'];assert c.req('/api/source')==raw
    s2=MobileServer(tmp_path,ROOT/'app/src/main/assets/web',4096,2000)
    try:s2.recover();assert s2.sha==digest and s2.layers==state['layers']
    finally:s2.server_close()

def test_mobile_multi_material(server):
    from test_assist import named
    from livery.engine import encode
    s,c=server;g=named();raw=encode(g.doc,g.binary,g.other);r=c.req('/api/import',raw,True);pairs=[[x['material'],x['mesh']] for x in r['analysis']['surfaces'] if x['suggested']];assert pairs==[[0,0],[1,2]]
    q={'sha256':r['sha256'],'chosen':pairs,'settings':{'pattern':'Solid','colors':['#aabbcc']},'projection':'UV','zone':'All'}
    with pytest.raises(urllib.error.HTTPError):c.req('/api/apply',{**q,'chosen':[[0,1]]})
    r=c.req('/api/apply',q);assert len(r['layers'])==2;j=c.req('/api/bake',{'sha256':r['sha256']});assert c.done(j['id'])['state']=='done';out=GLB(c.req('/api/download/job/'+j['id']));assert out.doc['meshes'][1]==g.doc['meshes'][1]

def test_mobile_cancel(server):
    from test_assist import named
    from livery.engine import encode
    s,c=server;g=named();raw=encode(g.doc,g.binary,g.other);r=c.req('/api/import',raw,True);r=c.req('/api/apply',{'sha256':r['sha256'],'chosen':[[0,0]],'settings':{'pattern':'Solid'}});gate=threading.Event();entered=threading.Event()
    def wait(g,l,d,progress):entered.set();gate.wait(5);progress('Checkpoint',50);raise AssertionError('Expected cancellation')
    s.queue.runner=wait
    j=c.req('/api/bake',{'sha256':r['sha256']});assert entered.wait(5)
    try:assert c.req('/api/job/cancel',{'id':j['id']})['state']=='cancelling'
    finally:gate.set()
    assert c.done(j['id'])['state']=='cancelled';assert c.req('/api/state')['revision']==r['revision']
