import hashlib,io,json,os,subprocess,sys,zipfile,base64
from pathlib import Path
from collections import Counter
import numpy as np
import pytest
from livery.automotive import PRESETS,LAYOUTS,normalize,carrier,maps,sample,mask_for
from livery.engine import GLB,encode
from livery.advanced import bake
from livery.assist import inspect
from livery.workspace import validate_export
from mobile_effects import layers_for
from mobile_graphics import material_map
from test_assist import named
from test_mobile import server
from test_mobile_design import setup
from test_mobile_graphics import job

def test_catalog_maps():
    assert len(PRESETS)==100 and set(Counter(v['category'] for v in PRESETS.values()).values())=={10}
    assert len({hashlib.sha256(sample(q,96).tobytes()).hexdigest() for q in PRESETS.values()})==100
    q={**PRESETS['Disco Silver'],'orangePeel':.65};a=maps((256,128),q);b=maps((256,128),q);assert all(x.tobytes()==y.tobytes() for x,y in zip(a,b));assert np.asarray(a[2])[...,0].std()>2
    with pytest.raises(ValueError):normalize({'flakeDensity':float('nan')})
    with pytest.raises(ValueError):normalize({'base':'red'})
    with pytest.raises(ValueError):maps((2049,128),q)
    def stop():raise RuntimeError('cancelled')
    with pytest.raises(RuntimeError,match='cancelled'):maps((256,256),q,stop)

def test_layouts_and_candy():
    y,x=np.mgrid[-.5:.5:128j,-.5:.5:128j].astype(np.float32);z=.5-y*y-x*.1
    seen=set()
    for layout in LAYOUTS:
        m,t=mask_for(x,y,z,normalize({'layout':layout}));seen.add(hashlib.sha256(m.tobytes()+t.tobytes()).hexdigest());assert m.min()>=0 and m.max()<=1
    assert len(seen)==len(LAYOUTS)
    q=normalize({'preset':'Candy Apple Red'});assert maps((128,128),q)[0].tobytes()!=maps((128,128),{**q,'candyDepth':0})[0].tobytes();assert maps((128,128),q)[0].tobytes()!=maps((128,128),{**q,'undercoat':'#101010'})[0].tobytes()
    q=normalize({'preset':'Venom Shift'});assert sample(q,128,-60).tobytes()!=sample(q,128,60).tobytes()

def test_bake_maps_protection():
    g=named();before=encode(g.doc,g.binary,g.other);q={'preset':'Candy Apple Red','orangePeel':.65,'layout':'Double stripe','graphicMetallic':1,'graphicRoughness':.08};layers=layers_for(g,inspect(g),{'chosen':[[0,0]],'effect':carrier(q)},512);out=GLB(bake(g,layers)[0]);assert validate_export(out,g)['valid'];assert encode(g.doc,g.binary,g.other)==before;assert out.doc['meshes'][1:]==g.doc['meshes'][1:];assert out.doc['materials'][0]==g.doc['materials'][0];m=out.doc['meshes'][0]['primitives'][0]['material'];mat=out.doc['materials'][m];assert mat['extras']['rebelAutomotive']['preset']=='Candy Apple Red';assert mat['extensions']['KHR_materials_clearcoat']['clearcoatFactor']==1.;assert np.asarray(material_map(out,m,'metallic')).std()>0;assert np.asarray(material_map(out,m,'normal'))[...,0].std()>0
    with pytest.raises(ValueError):layers_for(g,inspect(g),{'chosen':[[0,1]],'effect':carrier(q)},512)

def test_library_api_and_roundtrip(server):
    s,c=server;raw,q=setup(c);assert len(c.req('/api/config')['automotivePresets'])==100;f={'preset':'Venom Shift','orangePeel':.4};a=c.req('/api/automotive/preview',{'formula':f,'size':128});assert a==c.req('/api/automotive/preview',{'formula':f,'size':128});assert s.automotive.cache.hits==1
    r=c.req('/api/automotive/library',{'action':'save','name':'Show paint','formula':f});id=r['formulas'][0]['id'];doc=c.req('/api/automotive/package');assert c.req('/api/automotive/library',{'action':'favorite','name':'Venom Shift'})['favorites']==['Venom Shift'];c.req('/api/automotive/library',{'action':'delete','id':id});assert c.req('/api/automotive/library',{'action':'import','document':doc})['formulas'][0]['formula']==normalize(f)
    req={'sha256':q['sha256'],'chosen':[[0,0]],'formula':f};j=c.req('/api/automotive/draft',req);assert c.done(j['id'])['state']=='done';assert c.req('/api/state')['layers']==[];c.req('/api/job/dismiss',{'id':j['id']});r=c.req('/api/automotive/add',req);assert r['layers'][0]['specialEffect']['automotive']==normalize(f);p=c.req('/api/download/project/'+r['revision']);assert c.req('/api/project/import',json.dumps(p).encode(),True)['layers']==r['layers'];assert c.req('/api/source')==raw
    _,a=job(c,q,kind='photo',environment='auto-showroom',view='top');_,b=job(c,q,kind='photo',environment='garage',view='top');assert a!=b
    _,b=job(c,q,kind='package',filename='Auto',views=['top'],cardStyle='car-show',environment='garage',includeBlueprint=False,includeContact=False)
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        assert z.testzip() is None;assert 'photos/Auto-card.png' in z.namelist();manifest=json.loads(z.read('manifest.json'));assert any(k.endswith(':normal') for k in manifest['textureFiles']);assert any(k.endswith(':metallic') for k in manifest['textureFiles'])

def test_desktop(tmp_path):
    path=os.environ.get('DESKTOP_V100_ZIP')
    if not path:pytest.skip('Set DESKTOP_V100_ZIP')
    with zipfile.ZipFile(path) as z:z.extractall(tmp_path)
    desktop=tmp_path/'rebel_livery_studio_v1.0.0';root=Path(__file__).resolve().parents[1];subprocess.run([sys.executable,str(root/'desktop_compat/install_patch.py'),str(desktop)],check=True)
    g=named();raw=encode(g.doc,g.binary,g.other);layers=layers_for(g,inspect(g),{'chosen':[[0,0]],'effect':carrier({'preset':'Candy Sapphire','orangePeel':.4})},512);p=tmp_path/'project.json';p.write_text(json.dumps({'source':base64.b64encode(raw).decode(),'layers':layers}));out=tmp_path/'out.glb';subprocess.run([sys.executable,'-c',"import json,base64,sys;from livery.engine import GLB;from livery.advanced import bake;p=json.load(open(sys.argv[1]));open(sys.argv[2],'wb').write(bake(GLB(base64.b64decode(p['source'])),p['layers'])[0])",str(p),str(out)],cwd=desktop,check=True);a=GLB(bake(g,layers)[0]);b=GLB(out.read_bytes());assert a.doc['materials']==b.doc['materials'];assert a.image(len(a.doc['images'])-1).tobytes()==b.image(len(b.doc['images'])-1).tobytes()

def test_real_f22():
    path=os.environ.get('F22_TEST_GLB')
    if not path:pytest.skip('Set F22_TEST_GLB')
    raw=Path(path).read_bytes();g=GLB(raw);layers=layers_for(g,inspect(g),{'chosen':[[0,0]],'effect':carrier({'preset':'Liquid Gold','orangePeel':.2})},1024);out=GLB(bake(g,layers)[0]);assert validate_export(out,g)['valid'];assert out.doc['meshes'][1:]==g.doc['meshes'][1:];assert Path(path).read_bytes()==raw;mat=out.doc['meshes'][0]['primitives'][0]['material'];assert np.asarray(material_map(out,mat,'metallic')).min()==255
