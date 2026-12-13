import base64, io, json, os, threading, urllib.error, zipfile
from pathlib import Path
import pytest
from PIL import Image
from test_mobile import server
from test_mobile_design import setup
from livery.engine import GLB, png
from livery.workspace import validate_export
from mobile_graphics import GraphicsQueue, material_map, photo_options

def job(c,q,**extra):
    j=c.req('/api/graphics/submit',{'sha256':q['sha256'],'size':256,**extra});done=c.done(j['id']);assert done['state']=='done',done
    return j,c.req('/api/download/asset/'+j['id'])

def test_photo_and_cache(server):
    s,c=server;raw,q=setup(c);j,b=job(c,q,source='original',kind='photo',view='top');im=Image.open(io.BytesIO(b));assert im.size==(256,192) and im.mode=='RGBA';assert im.getchannel('A').getextrema()==(0,255)
    assert job(c,q,source='original',kind='photo',view='top')[1]==b;assert s.graphics.cache.hits==1
    assert c.req('/api/source')==raw
    with pytest.raises(urllib.error.HTTPError):c.req('/api/download/job/'+j['id'])
    assert job(c,q,source='original',kind='photo',view='custom',azimuth=35,elevation=10,environment='studio',exposure=1.2)[1]!=b

def test_background_and_profiles(server):
    s,c=server;raw,q=setup(c);p=png(Image.new('RGBA',(32,32),(255,0,0,255)));r=c.req('/api/graphics/background',p,True);k=r['id'];assert c.req('/api/graphics/background',p,True)['id']==k
    opts={'size':256,'environment':'photo','background':k,'view':'left'};r=c.req('/api/graphics/library',{'action':'save','name':'Red','value':opts});assert r['photos'][0]['value']==opts
    _,b=job(c,q,**opts);assert Image.open(io.BytesIO(b)).getpixel((0,0))==(255,0,0,255)
    assert c.req('/api/graphics/library',{'action':'save','kind':'exports','name':'Game','value':{'size':256,'filename':'F22','views':['top']}})['exports'][0]['name']=='Game'
    assert c.req('/api/graphics/library',{'action':'delete-background','id':k})['backgrounds']==[]

def test_material_roundtrip_and_protection(server):
    s,c=server;raw,q=setup(c);c.req('/api/apply',q);r=c.req('/api/material/add',{'sha256':q['sha256'],'chosen':[[0,0]],'options':{'roughness':.2,'metallic':.7,'brightness':1.2}});assert r['layers'][-1]['materialEdit']=={'roughness':.2,'metallic':.7}
    j=c.req('/api/bake',{'sha256':q['sha256']});assert c.done(j['id'])['state']=='done';g=GLB(c.req('/api/download/job/'+j['id']));orig=GLB(raw);assert validate_export(g,orig)['valid'];assert g.doc['meshes'][1]==orig.doc['meshes'][1];mat=g.doc['meshes'][0]['primitives'][0]['material'];assert material_map(g,mat,'roughness').getextrema()==(51,51);assert material_map(g,mat,'metallic').getextrema()==(178,178)
    p=c.req('/api/download/project/'+r['revision']);assert c.req('/api/project/import',json.dumps(p).encode(),True)['layers']==r['layers'];assert c.req('/api/source')==raw
    with pytest.raises(urllib.error.HTTPError):c.req('/api/material/add',{'sha256':q['sha256'],'chosen':[[0,1]],'options':{'roughness':.5}})
    _,b=job(c,q,kind='comparison',material=0,mesh=0,map='roughness');assert Image.open(io.BytesIO(b)).width==640

def test_import_maps(server):
    s,c=server;raw,q=setup(c);img=base64.b64encode(png(Image.new('RGBA',(32,32),(120,140,180,255)))).decode();normal=base64.b64encode(png(Image.new('RGBA',(32,32),(128,128,255,255)))).decode()
    r=c.req('/api/material/add',{'sha256':q['sha256'],'chosen':[[0,0]],'options':{'base_image':img,'normal_image':normal,'normal_strength':2}});assert r['layers'][0]['imported'];j=c.req('/api/bake',{'sha256':q['sha256']});assert c.done(j['id'])['state']=='done';g=GLB(c.req('/api/download/job/'+j['id']));mat=g.doc['meshes'][0]['primitives'][0]['material'];assert g.doc['materials'][mat]['normalTexture']['scale']==2
    _,b=job(c,q,kind='texture',material=0,mesh=0,map='baseColor');assert Image.open(io.BytesIO(b)).getpixel((0,0))[:3]==(120,140,180)

def test_asset_bundle(server):
    s,c=server;raw,q=setup(c);j,b=job(c,q,kind='package',filename='../My Aircraft',views=['front','left'],source='original');assert j['filename']=='My-Aircraft.zip'
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        assert z.testzip() is None and 'My-Aircraft.glb' in z.namelist();assert any('blueprint' in p for p in z.namelist());assert any('card.png' in p for p in z.namelist());assert any(p.startswith('textures/') for p in z.namelist());assert validate_export(GLB(z.read('My-Aircraft.glb')),GLB(raw))['valid'];assert json.loads(z.read('manifest.json'))['geometryValidation']['valid']

def test_asset_cancel(tmp_path):
    queue=GraphicsQueue(tmp_path);entered=threading.Event();release=threading.Event()
    def runner(progress):entered.set();release.wait(5);progress('render',60);return b'bytes'
    try:
        j=queue.submit_asset('test','image/png','test.png',runner);assert entered.wait(3);queue.cancel(j['id']);release.set();queue.pool.shutdown(wait=True);assert queue.status(j['id'])['state']=='cancelled';assert not list(tmp_path.glob('*.glb'))
    finally:release.set();queue.close()

def test_limits_and_pure_pbr(server):
    s,c=server;raw,q=setup(c);orig=GLB(raw);r=c.req('/api/material/add',{'sha256':q['sha256'],'chosen':[[0,0]],'options':{'roughness':.35}});j=c.req('/api/bake',{'sha256':q['sha256']});assert c.done(j['id'])['state']=='done';g=GLB(c.req('/api/download/job/'+j['id']));mat=g.doc['meshes'][0]['primitives'][0]['material'];assert g.doc['materials'][mat]['pbrMetallicRoughness']['baseColorTexture']==orig.doc['materials'][0]['pbrMetallicRoughness']['baseColorTexture']
    with pytest.raises(ValueError):photo_options({'size':2048},1024)
    with pytest.raises(ValueError):photo_options({'zoom':float('nan')},1024)
    with pytest.raises(urllib.error.HTTPError):c.req('/api/graphics/submit',{'sha256':q['sha256'],'size':2048})

def test_real_f22_graphics(server):
    path=os.environ.get('F22_TEST_GLB')
    if not path:pytest.skip('Set F22_TEST_GLB')
    s,c=server;raw=Path(path).read_bytes();r=c.req('/api/import',raw,True);q={'sha256':r['sha256'],'chosen':[[0,0]],'settings':{'pattern':'Solid','colors':['#526779']},'projection':'UV','forward':'+X'};c.req('/api/apply',q);c.req('/api/material/add',{'sha256':q['sha256'],'chosen':[[0,0]],'options':{'roughness':.4,'metallic':.15}});j,b=job(c,q,kind='photo',forward='+X',size=512,view='three-quarter');assert Image.open(io.BytesIO(b)).getchannel('A').getbbox();assert c.req('/api/source')==raw


def test_material_desktop_interchange(tmp_path):
    import subprocess,sys,hashlib
    from test_assist import named
    from livery.engine import encode
    from livery.advanced import bake
    from livery.assist import inspect
    from mobile_server import mobile_decode
    from mobile_graphics import material_layers
    zpath=os.environ.get('DESKTOP_V100_ZIP')
    if not zpath:pytest.skip('Set DESKTOP_V100_ZIP')
    with zipfile.ZipFile(zpath) as z:z.extractall(tmp_path)
    desktop=tmp_path/'rebel_livery_studio_v1.0.0';root=Path(__file__).resolve().parents[1]
    subprocess.run([sys.executable,str(root/'desktop_compat/install_patch.py'),str(desktop)],check=True)
    g=named();raw=encode(g.doc,g.binary,g.other);im=base64.b64encode(png(Image.new('RGBA',(16,16),(128,128,255,255)))).decode();layers=material_layers(g,inspect(g),{'chosen':[[0,0]],'options':{'brightness':1.2,'roughness':.3,'normal_image':im,'normal_strength':1.5}},512)
    project=tmp_path/'material.livery';project.write_text(json.dumps({'version':2,'source':base64.b64encode(raw).decode(),'sha256':hashlib.sha256(raw).hexdigest(),'layers':layers}));out=tmp_path/'desktop.glb'
    script="import base64,json,sys;from livery.advanced import bake;from livery.engine import GLB;from livery.server import decode_image;p=json.load(open(sys.argv[1]));open(sys.argv[2],'wb').write(bake(GLB(base64.b64decode(p['source'])),p['layers'],decode_image)[0])"
    subprocess.run([sys.executable,'-c',script,str(project),str(out)],cwd=desktop,check=True)
    a,b=GLB(bake(g,layers,mobile_decode)[0]),GLB(out.read_bytes());assert validate_export(b,g)['valid'];assert a.doc['meshes']==b.doc['meshes'];assert a.doc['materials']==b.doc['materials'];assert a.image(len(a.doc['images'])-1).tobytes()==b.image(len(b.doc['images'])-1).tobytes()
