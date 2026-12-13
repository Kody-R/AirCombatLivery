import base64, hashlib, io, json, os, subprocess, sys, urllib.error, zipfile
from pathlib import Path
import numpy as np
import pytest
from PIL import Image
from livery.effects import PRESETS,normalize,textures,sample
from livery.engine import GLB,encode,PATTERNS,PALETTES
from livery.catalog import SIGNATURES,FINISHES
from livery.advanced import bake
from livery.assist import inspect
from livery.workspace import validate_export
from mobile_effects import layers_for
from mobile_graphics import material_map
from test_mobile import server
from test_mobile_design import setup
from test_mobile_graphics import job
from test_assist import named

def test_effect_catalog_and_unique_samples():
    assert len(PRESETS)==30 and len(PATTERNS)==68 and len(PALETTES)==78 and len(SIGNATURES)==50
    assert len(FINISHES)>=15
    digests=set()
    for name in PRESETS:
        a,b=textures((128,128),{'preset':name});digests.add(hashlib.sha256(a.tobytes()).hexdigest());assert a.tobytes()==textures((128,128),{'preset':name})[0].tobytes()
        assert sample({'preset':name},128,'sphere').size==(128,128)
        if b:assert np.asarray(b).min()==0 and np.asarray(b).max()>40
    assert len(digests)==30

def test_effect_controls_and_tiled_cancel():
    q={'preset':'Damascus Steel'};a,_=textures((256,256),q);b,_=textures((256,256),{**q,'direction':90});assert a.tobytes()!=b.tobytes()
    assert a.tobytes()!=textures((256,256),{**q,'overlay':'Angular Splinter','blend':.6})[0].tobytes()
    _,e=textures((128,128),{'preset':'Neon Circuit','selective':False});assert len(np.unique(np.asarray(e).reshape(-1,3),axis=0))==1
    for q in ({'emission':5},{'metallic':float('nan')},{'highlight':'bad'},{'seed':-1}):
        with pytest.raises(ValueError):normalize(q)
    with pytest.raises(ValueError):textures((4096,512),{})
    calls=[]
    def checkpoint():
        calls.append(1)
        if len(calls)==3:raise RuntimeError('cancelled')
    with pytest.raises(RuntimeError,match='cancelled'):textures((512,512),{'preset':'Neon Circuit'},checkpoint)

def test_extension_values_and_protected_geometry():
    g=named();report=inspect(g);q={'chosen':[[0,0]],'effect':{'preset':'Hologrid','iridescence':.72,'clearcoat':.61,'brush':.5,'direction':45,'emission':2.4}}
    layers=layers_for(g,report,q,512);out=GLB(bake(g,layers)[0]);assert validate_export(out,g)['valid'];assert out.doc['meshes'][1:]==g.doc['meshes'][1:];assert out.doc['materials'][0]==g.doc['materials'][0];mat=out.doc['meshes'][0]['primitives'][0]['material'];m=out.doc['materials'][mat];x=m['extensions'];assert x['KHR_materials_iridescence']['iridescenceFactor']==.72 and x['KHR_materials_clearcoat']['clearcoatFactor']==.61 and x['KHR_materials_emissive_strength']['emissiveStrength']==2.4;assert x['KHR_materials_anisotropy']['anisotropyStrength']==.5;assert set(x)<=set(out.doc['extensionsUsed']);em=material_map(out,mat,'emissive');assert max(em.size)==512 and np.asarray(em).max()>0
    with pytest.raises(ValueError):layers_for(g,report,{**q,'chosen':[[0,1]]},512)
    for preset in ('Mirror Gold','Mirror Silver'):
        a=GLB(bake(g,layers_for(g,report,{'chosen':[[0,0]],'effect':{'preset':preset}},512))[0]);p=a.doc['materials'][a.doc['meshes'][0]['primitives'][0]['material']]['pbrMetallicRoughness'];assert p['metallicFactor']==1 and p['roughnessFactor']<=.055;assert 'metallicRoughnessTexture' not in p

def test_effect_api_library_draft_recovery(server):
    s,c=server;raw,q=setup(c);effect={'preset':'Neon Circuit','seed':10};req={'sha256':q['sha256'],'chosen':[[0,0]],'effect':effect};config=c.req('/api/config');assert len(config['effectPresets'])==30 and 'emissive' in config['materialMaps']
    first=c.req('/api/effects/preview',{'effect':effect,'shape':'sphere','size':128});assert Image.open(io.BytesIO(first)).size==(128,128);assert c.req('/api/effects/preview',{'effect':effect,'shape':'sphere','size':128})==first and s.effects.cache.hits==1
    assert c.req('/api/effects/library',{'action':'favorite','name':'Neon Circuit'})['favorites']==['Neon Circuit'];assert c.req('/api/effects/library',{'action':'save','name':'Test neon','effect':effect})['custom'][0]['name']=='Test neon'
    j=c.req('/api/effects/draft',req);assert c.done(j['id'])['state']=='done';assert c.req('/api/state')['layers']==[];assert c.req('/api/source')==raw
    with pytest.raises(urllib.error.HTTPError):c.req('/api/download/job/'+j['id'])
    assert GLB(c.req('/api/download/preview/'+j['id'])).doc['materials'][-1]['emissiveTexture'];c.req('/api/job/dismiss',{'id':j['id']})
    r=c.req('/api/effects/add',req);assert r['layers'][0]['specialEffect']['preset']=='Neon Circuit';assert c.req('/api/effects/library')['recent'][0]['effect']['seed']==10
    r=c.req('/api/layers',{'sha256':q['sha256'],'action':'effect-values','index':0,'effect':{'preset':'Oil Slick'}});assert r['layers'][0]['specialEffect']['preset']=='Oil Slick'
    r=c.req('/api/history',{'sha256':q['sha256'],'action':'undo'});assert r['layers'][0]['specialEffect']['preset']=='Neon Circuit'
    project=c.req('/api/download/project/'+r['revision']);assert c.req('/api/project/import',json.dumps(project).encode(),True)['layers']==r['layers'];assert c.req('/api/source')==raw
    with pytest.raises(urllib.error.HTTPError):c.req('/api/effects/add',{**req,'chosen':[[0,1]]})

def test_effect_assets_and_profiles(server):
    s,c=server;raw,q=setup(c);c.req('/api/effects/add',{'sha256':q['sha256'],'chosen':[[0,0]],'effect':{'preset':'Neon Circuit'}})
    _,b=job(c,q,kind='package',filename='Collector',views=['top'],cardStyle='neon',environment='reflection',includeBlueprint=False,includeContact=False)
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        assert z.testzip() is None;manifest=json.loads(z.read('manifest.json'));assert any(k.endswith(':emissive') for k in manifest['textureFiles']);assert 'photos/Collector-card.png' in z.namelist();assert validate_export(GLB(z.read('Collector.glb')),GLB(raw))['valid']
    _,b=job(c,q,kind='texture',material=0,mesh=0,map='emissive');assert max(Image.open(io.BytesIO(b)).size)==1024
    _,a=job(c,q,kind='photo',environment='reflection',view='top');_,b=job(c,q,kind='photo',environment='showroom',view='top');assert a!=b
    p={'size':256,'environment':'showroom','cardStyle':'collector','views':['top']};assert c.req('/api/graphics/library',{'action':'save','kind':'exports','name':'Premium','value':p})['exports'][0]['value']==p

def test_desktop_effect_interchange(tmp_path):
    zpath=os.environ.get('DESKTOP_V100_ZIP')
    if not zpath:pytest.skip('Set DESKTOP_V100_ZIP')
    with zipfile.ZipFile(zpath) as z:z.extractall(tmp_path)
    desktop=tmp_path/'rebel_livery_studio_v1.0.0';root=Path(__file__).resolve().parents[1]
    subprocess.run([sys.executable,str(root/'desktop_compat/install_patch.py'),str(desktop)],check=True)
    g=named();raw=encode(g.doc,g.binary,g.other);layers=layers_for(g,inspect(g),{'chosen':[[0,0]],'effect':{'preset':'Hologrid'}},512);p=tmp_path/'effect.livery';p.write_text(json.dumps({'version':2,'source':base64.b64encode(raw).decode(),'layers':layers}));out=tmp_path/'desktop.glb'
    script="import json,base64,sys;from livery.engine import GLB;from livery.advanced import bake;p=json.load(open(sys.argv[1]));open(sys.argv[2],'wb').write(bake(GLB(base64.b64decode(p['source'])),p['layers'])[0])"
    subprocess.run([sys.executable,'-c',script,str(p),str(out)],cwd=desktop,check=True);a=GLB(bake(g,layers)[0]);b=GLB(out.read_bytes());assert a.doc['materials']==b.doc['materials'];assert a.image(len(a.doc['images'])-1).tobytes()==b.image(len(b.doc['images'])-1).tobytes()

def test_real_f22_effect(server):
    path=os.environ.get('F22_TEST_GLB')
    if not path:pytest.skip('Set F22_TEST_GLB')
    s,c=server;raw=Path(path).read_bytes();r=c.req('/api/import',raw,True);q={'sha256':r['sha256'],'chosen':[[0,0]],'effect':{'preset':'Neon Circuit'}};c.req('/api/effects/add',q);j=c.req('/api/bake',{'sha256':r['sha256']});done=c.done(j['id']);assert done['state']=='done',done
    g=GLB(c.req('/api/download/job/'+j['id']));orig=GLB(raw);assert validate_export(g,orig)['valid'];assert g.doc['meshes'][1:]==orig.doc['meshes'][1:] and c.req('/api/source')==raw;mat=g.doc['meshes'][0]['primitives'][0]['material'];assert np.asarray(material_map(g,mat,'emissive')).max()>0
