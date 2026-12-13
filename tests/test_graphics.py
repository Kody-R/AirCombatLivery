import io,zipfile,shutil
import pytest
import numpy as np
from PIL import Image
from test_advanced import fixture
from livery.engine import GLB,encode,settings
from livery.graphics import edit_material,components,blueprint,package,diagnostics
from livery.graphics_api import GraphicsDocuments
from livery.advanced import Scene,zone_mask

def test_material_isolation():
    g=fixture();out,idx=edit_material(g,0,[0],{'roughness':.25,'metallic':.75,'normal_strength':2});q=GLB(out);assert q.doc['meshes'][1:]==g.doc['meshes'][1:];assert q.doc['materials'][:2]==g.doc['materials'];assert q.binary.startswith(g.binary);p=q.doc['materials'][idx];im=q.image(q.doc['textures'][p['pbrMetallicRoughness']['metallicRoughnessTexture']['index']]['source']);assert im.getpixel((0,0))[1:3]==(64,191);assert p['normalTexture']['scale']==2

def test_material_mask():
    g=fixture();out,idx=edit_material(g,0,[0],{'roughness':0,'mask':'zero'},lambda _:Image.new('L',(4,4),0));q=GLB(out);m=q.doc['materials'][idx]['pbrMetallicRoughness'];im=q.image(q.doc['textures'][m['metallicRoughnessTexture']['index']]['source']);assert im.getpixel((0,0))[1]==255

def test_normal_map_replace():
    g=fixture();out,idx=edit_material(g,0,[0],{'normal_image':'normal'},lambda _:Image.new('RGB',(8,8),(128,128,255)));q=GLB(out);t=q.doc['materials'][idx]['normalTexture'];assert q.image(q.doc['textures'][t['index']]['source']).getpixel((0,0))==(128,128,255,255)

def test_bad_material():
    with pytest.raises(ValueError):edit_material(fixture(),0,[2],{'metallic':.3})
    with pytest.raises(ValueError):edit_material(fixture(),0,[0],{'metallic':2})

def test_glass():
    out,idx=edit_material(fixture(),0,[0],{'glass_alpha':.4});m=GLB(out).doc['materials'][idx];assert m['alphaMode']=='BLEND' and m['pbrMetallicRoughness']['baseColorFactor'][3]==.4

def test_component_recognition():
    g=fixture();g.doc['nodes'][0]['name']='Cockpit canopy';assert components(g)[0]['category']=='Cockpit/glass'

def test_blueprint():assert blueprint(fixture(),320).size==(320,208)

def test_assets():
    with zipfile.ZipFile(io.BytesIO(package(fixture(),{'size':96}))) as z:
        assert {'silhouette.png','aircraft.glb','card.png','blueprint.png','manifest.json','specifications.json'}<=set(z.namelist());assert Image.open(io.BytesIO(z.read('silhouette.png'))).mode=='RGBA'

def test_gif():
    with zipfile.ZipFile(io.BytesIO(package(fixture(),{'size':96,'kind':'gif','frames':4}))) as z:assert Image.open(io.BytesIO(z.read('turntable.gif'))).n_frames>=2

@pytest.mark.skipif(not shutil.which('ffmpeg'),reason='optional ffmpeg')
def test_mp4():
    with zipfile.ZipFile(io.BytesIO(package(fixture(),{'size':96,'kind':'mp4','frames':4}))) as z:assert b'ftyp' in z.read('turntable.mp4')[:16]

def test_documents():
    s=GraphicsDocuments();g=fixture();a=s.put(encode(g.doc,g.binary));b,_=s.action('edit',{'id':a['id'],'material':0,'meshes':[0],'options':{'roughness':.2}},lambda _:None);assert a['id']!=b['id'];assert len(s.get(a['id']).doc['materials'])==2;assert len(s.get(b['id']).doc['materials'])==3;s.close(b['id']);assert len(s.docs)==1

def test_comparison():
    s=GraphicsDocuments();g=fixture();a=s.put(encode(g.doc,g.binary));out,mime=s.action('compare',{'ids':[a['id'],a['id']],'size':96},None);assert mime=='image/png' and Image.open(io.BytesIO(out)).width==640

def test_pressure():
    g=fixture();scene=Scene(g);coords=np.zeros((1,1,3));mask=zone_mask(scene,coords,'Brush',{'strokes':[{'point':[0,0,0],'radius':.1,'pressure':.25}]});assert np.allclose(mask,.25)

def test_resolution_setting():assert settings({'resolution':8192})['resolution']==8192

def test_diagnostics():assert diagnostics()['cpu_count']>0

def test_adjustment_group():
    from livery.advanced import bake
    from test_advanced import layer
    g=fixture();a={**layer('#444444'),'mode':'UV'};b={**layer('#000000',adjustment={'brightness':2}),'mode':'UV'};_,p,_=bake(g,[a,b]);assert Image.open(io.BytesIO(p[0][0])).getpixel((0,0))[:3]==(136,136,136);b['group_enabled']=False;_,p,_=bake(g,[a,b]);assert Image.open(io.BytesIO(p[0][0])).getpixel((0,0))[:3]==(68,68,68)

def test_invert_mask():
    from livery.advanced import bake
    from test_advanced import layer
    g=fixture();l={**layer('#ff0000',mask='white',mask_invert=True),'mode':'UV'};_,p,_=bake(g,[l],lambda x:Image.new('L',(64,64),255) if x else None);assert Image.open(io.BytesIO(p[0][0])).getpixel((0,0))==(130,130,130,200)

def test_large_composite():
    from livery.engine import composite
    a=Image.new('RGBA',(8192,32),(128,128,128,200));p=Image.new('RGB',a.size,(64,80,96));out=composite(a,p,{'detail':0});assert out.size==a.size and out.getpixel((8191,31))==(64,80,96,200)

def test_graphics_http():
    import threading,urllib.request,json
    from livery.server import Server
    server=Server();th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
    try:
        g=fixture();raw=encode(g.doc,g.binary);url=server.url+'api/graphics/'
        def post(action,data,ctype='application/json'):
            req=urllib.request.Request(url+action,data=data,headers={'Content-Type':ctype});return urllib.request.urlopen(req,timeout=10).read()
        a=json.loads(post('import',raw,'application/octet-stream'));r=json.loads(post('edit',json.dumps({'id':a['id'],'material':0,'meshes':[0],'options':{'roughness':.3}}).encode()));assert r['id']!=a['id'];assert post('download',json.dumps({'id':a['id']}).encode())==raw;assert post('blueprint',json.dumps({'id':r['id'],'size':320}).encode()).startswith(b'\x89PNG');assert b'Graphics workbench' in urllib.request.urlopen(server.url+'graphics.html').read()
    finally:server.shutdown();server.server_close()

def test_formation():
    s=GraphicsDocuments();g=fixture();a=s.put(encode(g.doc,g.binary));out,mime=s.action('formation',{'ids':[a['id'],a['id']],'size':96},None);assert mime=='image/png' and Image.open(io.BytesIO(out)).size==(192,96)
