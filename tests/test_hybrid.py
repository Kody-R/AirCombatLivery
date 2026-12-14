import hashlib, json, io, os, subprocess, sys, base64, zipfile
from pathlib import Path
import numpy as np
import pytest
from livery.hybrid import catalog
from livery.automotive import PRESETS,normalize,full_maps,carrier,sample
from livery.engine import GLB,encode
from livery.advanced import bake
from livery.assist import inspect
from livery.workspace import validate_export
from mobile_effects import layers_for
from mobile_graphics import material_map
from test_assist import named
from test_mobile import server
from test_mobile_design import setup

def test_hybrid_catalog():
    c=catalog();assert len(c)==16 and len(PRESETS)==100
    assert len({hashlib.sha256(sample(q,96).tobytes()).hexdigest() for q in c.values()})==16
    q=c['Metallic Woodland'];a=full_maps((128,128),q);b=full_maps((128,128),q)
    assert a[0].tobytes()==b[0].tobytes() and a[1].tobytes()==b[1].tobytes()
    assert a[0].tobytes()!=full_maps((128,128),PRESETS[q['preset']])[0].tobytes()
    assert a[1].tobytes()==full_maps((128,128),PRESETS[q['preset']])[1].tobytes()
    assert 'hybrid' not in normalize(PRESETS[q['preset']])
    for bad in [{'pattern':'invalid'},{'depth':float('nan')},{'colors':['red']},{'effect':'invalid'}]:
        with pytest.raises(ValueError):normalize({**q,'hybrid':bad})

def test_hybrid_relief_and_emission():
    q=catalog()['Neon Digital'];q['hybrid'].update(relief='Carbon fiber',tintGlow=True,glowColor='#FF0000');q['orangePeel']=.3
    b,m,n,e=full_maps((128,128),q);assert n is not None and np.asarray(n)[...,0].std()>2
    assert e is not None and np.asarray(e)[...,0].max()>0 and np.asarray(e)[...,1:].max()==0
    assert full_maps((128,128),{**q,'hybrid':{**q['hybrid'],'effectBlend':0}})[3] is None
    def stop():raise RuntimeError('cancel')
    with pytest.raises(RuntimeError,match='cancel'):full_maps((256,256),q,stop)

def test_hybrid_glb_protection():
    g=named();raw=encode(g.doc,g.binary,g.other);q=catalog()['Neon Digital'];q['hybrid']['relief']='Raised engraving'
    layers=layers_for(g,inspect(g),{'chosen':[[0,0]],'effect':carrier(q)},512);out=GLB(bake(g,layers)[0]);assert validate_export(out,g)['valid'];assert encode(g.doc,g.binary,g.other)==raw
    assert out.doc['meshes'][1:]==g.doc['meshes'][1:] and out.doc['materials'][0]==g.doc['materials'][0]
    m=out.doc['meshes'][0]['primitives'][0]['material'];mat=out.doc['materials'][m]
    assert mat['extras']['rebelAutomotive']['hybrid']['pattern']=='Digital';assert mat['emissiveTexture'] and mat['normalTexture'] and mat['pbrMetallicRoughness']['metallicRoughnessTexture'];assert max(mat['emissiveFactor'])>0
    with pytest.raises(ValueError):layers_for(g,inspect(g),{'chosen':[[0,1]],'effect':carrier(q)},512)

def test_hybrid_mobile_library(server):
    s,c=server;raw,state=setup(c);q=c.req('/api/config')['hybridPresets']['Candy Carbon'];payload={'sha256':state['sha256'],'chosen':[[0,0]],'formula':q}
    assert len(c.req('/api/config')['hybridPresets'])==16
    a=c.req('/api/automotive/preview',{'formula':q,'size':128});assert a==c.req('/api/automotive/preview',{'formula':q,'size':128})
    c.req('/api/automotive/library',{'action':'save','name':'Hybrid test','formula':q});assert c.req('/api/automotive/package')['formulas'][0]['formula']==q
    j=c.req('/api/automotive/draft',payload);assert c.done(j['id'])['state']=='done';assert c.req('/api/state')['layers']==[];c.req('/api/job/dismiss',{'id':j['id']})
    r=c.req('/api/automotive/add',payload);assert r['layers'][0]['specialEffect']['automotive']==q
    doc=c.req('/api/download/project/'+r['revision']);assert c.req('/api/project/import',json.dumps(doc).encode(),True)['layers']==r['layers'];assert c.req('/api/source')==raw

def test_hybrid_desktop(tmp_path):
    path=os.environ.get('DESKTOP_V100_ZIP')
    if not path:pytest.skip('Set DESKTOP_V100_ZIP')
    with zipfile.ZipFile(path) as z:z.extractall(tmp_path)
    desktop=tmp_path/'rebel_livery_studio_v1.0.0';root=Path(__file__).resolve().parents[1];subprocess.run([sys.executable,str(root/'desktop_compat/install_patch.py'),str(desktop)],check=True)
    g=named();raw=encode(g.doc,g.binary,g.other);layers=layers_for(g,inspect(g),{'chosen':[[0,0]],'effect':carrier(catalog()['Neon Digital'])},512);p=tmp_path/'project.json';p.write_text(json.dumps({'source':base64.b64encode(raw).decode(),'layers':layers}));out=tmp_path/'out.glb';subprocess.run([sys.executable,'-c',"import json,base64,sys;from livery.engine import GLB;from livery.advanced import bake;p=json.load(open(sys.argv[1]));open(sys.argv[2],'wb').write(bake(GLB(base64.b64decode(p['source'])),p['layers'])[0])",str(p),str(out)],cwd=desktop,check=True);a=GLB(bake(g,layers)[0]);b=GLB(out.read_bytes());assert a.doc['materials']==b.doc['materials'];assert a.image(len(a.doc['images'])-1).tobytes()==b.image(len(b.doc['images'])-1).tobytes()

def test_hybrid_real_f22():
    path=os.environ.get('F22_TEST_GLB')
    if not path:pytest.skip('Set F22_TEST_GLB')
    raw=Path(path).read_bytes();g=GLB(raw);q=catalog()['Frozen Forged'];layers=layers_for(g,inspect(g),{'chosen':[[0,0]],'effect':carrier(q)},1024);out=GLB(bake(g,layers)[0]);assert validate_export(out,g)['valid'];assert out.doc['meshes'][1:]==g.doc['meshes'][1:];assert Path(path).read_bytes()==raw
