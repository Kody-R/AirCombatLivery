import numpy as np
from PIL import Image
import pytest
from pathlib import Path
import os,io
from livery.engine import GLB,encode,png
from livery.advanced import Scene,bake,zone_mask,orient,project,accessor

def fixture(overlap=False):
    binary=bytearray();views=[];access=[]
    def add(data):
        binary.extend(b'\0'*(-len(binary)%4));offset=len(binary);binary.extend(data);views.append({'buffer':0,'byteOffset':offset,'byteLength':len(data)});return len(views)-1
    def arr(a,typ):
        a=np.asarray(a,dtype='<f4');i=add(a.tobytes());access.append({'bufferView':i,'componentType':5126,'count':len(a),'type':typ});return len(access)-1
    # two panels, separate UV islands (or deliberately overlapping islands).
    p=[[-1,.5,-1],[1,.5,-1],[-1,.5,1],[-1,-.5,-1],[1,-.5,-1],[-1,-.5,1]]
    uv=[[.05,.05],[.45,.05],[.05,.9]]+([[.05,.05],[.45,.05],[.05,.9]] if overlap else [[.55,.05],[.95,.05],[.55,.9]])
    pos=arr(p,'VEC3');tex=arr(uv,'VEC2');iv=add(png(Image.new('RGBA',(64,64),(130,130,130,200))))
    mat={'name':'Body','pbrMetallicRoughness':{'baseColorTexture':{'index':0}},'normalTexture':{'index':0}}
    d={'asset':{'version':'2.0','extras':{'license':'test'}},'buffers':[{'byteLength':len(binary)}],'bufferViews':views,'accessors':access,'images':[{'bufferView':iv,'mimeType':'image/png'}],'textures':[{'source':0}],'materials':[mat,{'name':'Other','pbrMetallicRoughness':{'baseColorTexture':{'index':0}}}],'meshes':[{'primitives':[{'material':0,'attributes':{'POSITION':pos,'TEXCOORD_0':tex}}]},{'primitives':[{'material':0,'attributes':{'POSITION':pos,'TEXCOORD_0':tex}}]},{'primitives':[{'material':1,'attributes':{'POSITION':pos,'TEXCOORD_0':tex}}]}],'nodes':[{'mesh':0},{'mesh':1,'translation':[0,0,4]},{'mesh':2,'translation':[0,0,8]}],'scenes':[{'nodes':[0,1,2]}]};return GLB(encode(d,bytes(binary)))

def layer(color,zone='All',meshes=[0],mat=0,**kw):return {'material':mat,'meshes':meshes,'settings':{'pattern':'Solid','colors':[color],'detail':0},'mode':'Top','zone':zone,**kw}

def test_zones():
    m=fixture();out,pr,r=bake(m,[layer('#ff0000','Upper'),layer('#0000ff','Lower')]); im=Image.open(io.BytesIO(pr[0][0]));assert im.getpixel((8,8))==(255,0,0,200);assert im.getpixel((40,8))==(0,0,255,200);assert im.getpixel((62,62))==(130,130,130,200);assert r[0]['overlap_texels']==0;g=GLB(out);assert g.doc['accessors']==m.doc['accessors'];assert g.doc['meshes'][1:]==m.doc['meshes'][1:];assert g.binary.startswith(m.binary);assert g.doc['asset']['extras']['license']=='test'

def test_overlap():
    m=fixture(True);_,_,r=bake(m,[layer('#ff0000')]);assert r[0]['overlap_texels']>0

def test_order_disable():
    m=fixture();a=layer('#ff0000');b=layer('#0000ff');out,pr,_=bake(m,[a,b]);assert Image.open(io.BytesIO(pr[0][0])).getpixel((8,8))[:3]==(0,0,255);b['enabled']=False;_,pr,_=bake(m,[a,b]);assert Image.open(io.BytesIO(pr[0][0])).getpixel((8,8))[:3]==(255,0,0)

def test_multi_material_and_subsets():
    m=fixture();out,pr,r=bake(m,[layer('#ff0000'),layer('#00ff00',meshes=[1]),layer('#0000ff',meshes=[2],mat=1)]);g=GLB(out);assert len(pr)==3;assert len({p['primitives'][0]['material'] for p in g.doc['meshes']})==3;assert [Image.open(io.BytesIO(t)).getpixel((8,8))[:3] for t,_ in pr]==[(255,0,0),(0,255,0),(0,0,255)]

def test_pick_and_brush():
    m=fixture();s=Scene(m);p=s.pick([-.5,3,-.5],[0,-1,0],0,[0]);assert p is not None;assert s.pick([-.5,3,-.5],[0,-1,0],0,[1]) is None;xyz=np.array([[[.1,0,0],[-.1,0,0],[.4,0,0]]]);mask=zone_mask(s,xyz,'Brush',{'strokes':[{'point':[.1,0,0],'radius':.05}],'symmetry':True});assert mask.tolist()==[[1,1,0]]

def test_orientation():
    p=np.array([[[1,2,3]]]);assert orient(p,{'forward':'+X'}).tolist()==[[[-3,2,1]]]

def test_projection_same_point():
    im=Image.fromarray(np.arange(12,dtype=np.uint8).reshape(2,2,3));xyz=np.array([[[.1,0,.2],[.1,.3,.2]]]);p=np.asarray(project(im,xyz,'Top',{}));assert np.array_equal(p[0,0],p[0,1])

def test_determinism_and_validation():
    m=fixture();a=layer('#ff0000');assert bake(m,[a])[0]==bake(m,[a])[0];with_bad={**a,'zone':'Nope'}
    with pytest.raises(ValueError):bake(m,[with_bad])
    with pytest.raises(ValueError):bake(m,[{**a,'enabled':False}])

def test_f22_layered():
    path=os.environ.get('F22_TEST_GLB');
    if not path:pytest.skip('Set F22_TEST_GLB')
    m=GLB(Path(path).read_bytes());o,pr,r=bake(m,[layer('#506080','Upper',forward='+X'),layer('#a0a0a0','Lower',forward='+X')]);g=GLB(o);assert r[0]['triangles']==26604;assert r[0]['overlap_texels']>0;assert g.doc['nodes']==m.doc['nodes'];assert g.doc['accessors']==m.doc['accessors'];assert g.doc['materials'][:4]==m.doc['materials'];assert g.doc['meshes'][1:]==m.doc['meshes'][1:];assert g.binary.startswith(m.binary)

def test_bake_and_pick_api():
    import base64,json,threading,urllib.request,urllib.error
    from livery.server import Server
    m=fixture();source=encode(m.doc,m.binary);s=Server();threading.Thread(target=s.serve_forever,daemon=True).start()
    def call(path,data,typ='application/json'):
        body=json.dumps(data).encode() if typ=='application/json' else data
        with urllib.request.urlopen(urllib.request.Request(s.url.rstrip('/')+path,data=body,headers={'Content-Type':typ}),timeout=30) as r:return json.loads(r.read())
    try:
        info=call('/api/import',source,'application/octet-stream');h=info['sha256'];pick=call('/api/pick',{'sha256':h,'origin':[-.5,3,-.5],'direction':[0,-1,0],'material':0,'meshes':[0]});assert pick['point'] is not None
        response=call('/api/bake',{'sha256':h,'layers':[layer('#ff0000'),layer('#0000ff','Lower')]});assert len(response['previews'])==1;assert GLB(base64.b64decode(response['glb'])).doc['asset']['extras']['rebelLivery']['layer_count']==2
        with pytest.raises(urllib.error.HTTPError):call('/api/bake',{'sha256':'wrong','layers':[layer('#ff0000')]})
    finally:s.shutdown();s.server_close()
