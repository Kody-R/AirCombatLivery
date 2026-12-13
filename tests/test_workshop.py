import base64,hashlib,json,os,subprocess,sys,zipfile
from pathlib import Path
import numpy as np
import pytest
from PIL import Image
from livery.effects import normalize,textures
from livery.workshop import RELIEFS,normalize_workshop,relief_maps
from livery.engine import GLB,encode,png
from livery.advanced import bake
from livery.assist import inspect
from livery.workspace import validate_export
from mobile_effects import layers_for
from mobile_graphics import material_map
from mobile_design import preferences,DEFAULT_PREFS
from test_assist import named
from test_mobile import server
from test_mobile_design import setup
from test_mobile_graphics import job

def data(im):return 'data:image/png;base64,'+base64.b64encode(png(im)).decode()

def test_relief_catalog_normal_maps():
    seen=set()
    for name in RELIEFS[1:]:
        q=normalize_workshop({'relief':name});h,n=relief_maps((128,128),q,42);seen.add(hashlib.sha256(n.tobytes()).hexdigest());assert n.mode=='RGB' and n.size==(128,128);assert np.asarray(n)[...,2].min()>127;assert n.tobytes()==relief_maps((128,128),q,42)[1].tobytes()
    assert len(seen)==10
    a=relief_maps((128,128),normalize_workshop({'relief':'Raised engraving'}),42)[1];b=relief_maps((128,128),normalize_workshop({'relief':'Recessed engraving'}),42)[1];assert np.max(np.abs(np.asarray(a,dtype=int)[...,:2]+np.asarray(b,dtype=int)[...,:2]-255))<=1
    def stop():raise RuntimeError('cancelled')
    with pytest.raises(RuntimeError,match='cancelled'):relief_maps((512,512),q,42,stop)

def test_mix_mask_and_custom_maps():
    mask=Image.new('L',(32,32),0);mask.paste(255,(16,0,32,32));em=Image.new('RGB',(32,32),'white');q={'preset':'Neon Circuit','workshop':{'relief':'Carbon fiber','mix':[{'effect':{'preset':'Molten Core'},'weight':.65}],'maps':{'mask':data(mask),'emissive':data(em)},'tintGlow':True,'glowColor':'#FF0000'}}
    base,e=textures((128,128),q);a=np.asarray(e);assert not a[:,:60].any();assert a[:,68:,0].min()==255;assert not a[...,1:].any();assert base.tobytes()!=textures((128,128),{'preset':'Neon Circuit'})[0].tobytes()
    q['workshop']['maskInvert']=True;assert np.asarray(textures((128,128),q)[1])[:,:60,0].min()==255
    with pytest.raises(ValueError):normalize({'workshop':{'mix':[{'effect':{'workshop':{}},'weight':1}]}})
    with pytest.raises(ValueError):normalize({'workshop':{'maps':{'normal':'not image'}}})
    with pytest.raises(ValueError):normalize({'workshop':{'depth':float('nan')}})

def test_workshop_glb_maps_and_protection():
    g=named();q={'effect':{'preset':'Mirror Gold','workshop':{'relief':'Raised engraving','collection':'Royal','rarity':'Legendary','maps':{'roughness':data(Image.new('L',(32,32),64)),'metallic':data(Image.new('L',(32,32),220))}}},'chosen':[[0,0]]};layers=layers_for(g,inspect(g),q,512);out=GLB(bake(g,layers)[0]);assert validate_export(out,g)['valid'];assert out.doc['meshes'][1:]==g.doc['meshes'][1:];assert out.doc['materials'][0]==g.doc['materials'][0];m=out.doc['meshes'][0]['primitives'][0]['material'];assert out.doc['materials'][m]['extras']['rebelWorkshop']['rarity']=='Legendary';assert material_map(out,m,'roughness').getextrema()==(64,64);assert material_map(out,m,'metallic').getextrema()==(220,220);assert np.asarray(material_map(out,m,'normal'))[...,0].std()>0
    with pytest.raises(ValueError):layers_for(g,inspect(g),{**q,'chosen':[[0,1]]},512)

def test_collection_roundtrip_cache_and_project(server):
    s,c=server;raw,q=setup(c);effect={'preset':'Neon Circuit','workshop':{'relief':'Hammered metal','collection':'Night','rarity':'Epic','mix':[{'effect':{'preset':'Voltage Surge'},'weight':.5}]}};r=c.req('/api/workshop/collections',{'action':'save','name':'Fusion','collection':'Night','rarity':'Epic','effect':effect})[0];doc=c.req('/api/download/collection/'+r['id']);assert doc['skins'][0]['name']=='Fusion';c.req('/api/workshop/collections',{'action':'delete','id':r['id']});assert c.req('/api/workshop/collections')==[];r2=c.req('/api/workshop/collections',{'action':'import','document':doc})[0];assert r2['effect']==r['effect'];assert r2['id']!=r['id'];before=s.effects.cache.hits
    a=c.req('/api/effects/preview',{'effect':effect,'size':128});assert c.req('/api/effects/preview',{'effect':effect,'size':128})==a and s.effects.cache.hits==before+1
    req={'sha256':q['sha256'],'chosen':[[0,0]],'effect':effect};j=c.req('/api/effects/draft',req);assert c.done(j['id'])['state']=='done';assert c.req('/api/state')['layers']==[];c.req('/api/job/dismiss',{'id':j['id']});p=c.req('/api/effects/add',req);project=c.req('/api/download/project/'+p['revision']);assert c.req('/api/project/import',json.dumps(project).encode(),True)['layers']==p['layers'];assert c.req('/api/source')==raw
    _,a=job(c,q,kind='card',cardStyle='collection',view='top');_,b=job(c,q,kind='card',cardStyle='standard',view='top');assert a!=b

def test_animation_settings():
    for mode in ('Pulse','Plasma','Circuit','Spectrum','Lava'):
        p=preferences({**DEFAULT_PREFS,'animationMode':mode,'animationSpeed':2,'animationDirection':-90,'animationIntensity':.6});assert p['animationMode']==mode and p['animationSpeed']==2
    with pytest.raises(ValueError):preferences({'animationSpeed':0})
    with pytest.raises(ValueError):preferences({'animationIntensity':float('nan')})

def test_workshop_desktop(tmp_path):
    path=os.environ.get('DESKTOP_V100_ZIP')
    if not path:pytest.skip('Set DESKTOP_V100_ZIP')
    with zipfile.ZipFile(path) as z:z.extractall(tmp_path)
    desktop=tmp_path/'rebel_livery_studio_v1.0.0';root=Path(__file__).resolve().parents[1];subprocess.run([sys.executable,str(root/'desktop_compat/install_patch.py'),str(desktop)],check=True)
    g=named();raw=encode(g.doc,g.binary,g.other);layers=layers_for(g,inspect(g),{'chosen':[[0,0]],'effect':{'preset':'Mirror Silver','workshop':{'relief':'Forged carbon','rarity':'Mythic'}}},512);p=tmp_path/'project.json';p.write_text(json.dumps({'source':base64.b64encode(raw).decode(),'layers':layers}));out=tmp_path/'out.glb';subprocess.run([sys.executable,'-c',"import json,base64,sys;from livery.engine import GLB;from livery.advanced import bake;p=json.load(open(sys.argv[1]));open(sys.argv[2],'wb').write(bake(GLB(base64.b64decode(p['source'])),p['layers'])[0])",str(p),str(out)],cwd=desktop,check=True);a=GLB(bake(g,layers)[0]);b=GLB(out.read_bytes());assert a.doc['materials']==b.doc['materials'];assert a.image(len(a.doc['images'])-1).tobytes()==b.image(len(b.doc['images'])-1).tobytes()
