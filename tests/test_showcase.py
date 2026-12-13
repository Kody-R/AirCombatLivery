import json,io,hashlib,os,subprocess,sys,zipfile
from pathlib import Path
import numpy as np
from PIL import Image
from livery.engine import GLB,generate,settings,PATTERNS,PALETTES,encode
from livery.catalog import SIGNATURES,FINISHES
from livery.showcase import REVISED,ARTISTIC,LOOKS,NEW_PALETTES,PLATED_FINISHES
from livery.advanced import bake
from livery.workspace import validate_export
from test_advanced import fixture,layer
from test_mobile import server

def test_legacy_catalog_unchanged():
    d=json.loads(Path(__file__).with_name('legacy_catalog_v040.json').read_text())
    assert set(d['patterns'])<=set(PATTERNS)
    assert {k:PALETTES[k] for k in d['palettes']}==d['palettes']
    assert {k:SIGNATURES[k] for k in d['signatures']}==d['signatures']
    assert {k:list(FINISHES[k]) for k in d['finishes']}==d['finishes']

def test_new_structures_and_seeded_output():
    images=[]
    for pattern in REVISED+ARTISTIC:
        s={'pattern':pattern,'colors':['#e8e8e8','#a0a0a0','#585858','#181818'],'rotation':0,'scale':69,'seed':42,'finish':'Original'}
        a=generate((128,128),s);assert a.tobytes()==generate((128,128),s).tobytes()
        assert len(np.unique(np.asarray(a).reshape(-1,3),axis=0))>=3,pattern
        images.append(np.asarray(a.convert('L'),float).ravel())
    c=np.corrcoef(images);np.fill_diagonal(c,0);assert np.max(c)<.90

def test_new_looks_and_blending():
    for name,*_ in LOOKS:
        s=SIGNATURES[name]['settings'];im=generate((96,96),s);assert im.size==(96,96)
    s=SIGNATURES['Neon Overdrive']['settings'];a=generate((96,96),s);b=generate((96,96),{**s,'secondary':'Halftone Pop','secondary_opacity':70});assert a.tobytes()!=b.tobytes()

def test_plating_pbr_and_protected_original():
    m=fixture();m.doc['materials'][0]['pbrMetallicRoughness']['metallicRoughnessTexture']={'index':0};raw=encode(m.doc,m.binary,m.other);m=GLB(raw)
    for name in ('Gold Plated','Silver Plated','Brushed Gold','Brushed Silver'):
        l=layer('#000000');l['mode']='UV';l['settings']={**SIGNATURES[name]['settings'],'detail':0,'resolution':512}
        result=GLB(bake(m,[l])[0]);p=result.doc['materials'][result.doc['meshes'][0]['primitives'][0]['material']]['pbrMetallicRoughness']
        assert p['metallicFactor']==1 and p['roughnessFactor']==FINISHES[l['settings']['finish']][0];assert 'metallicRoughnessTexture' not in p
        assert result.doc['materials'][0]==m.doc['materials'][0] and result.doc['meshes'][1:]==m.doc['meshes'][1:]
        assert result.binary.startswith(m.binary);assert validate_export(result,m)['valid']
        rgb=result.image(result.doc['textures'][p['baseColorTexture']['index']]['source']).getpixel((8,8))[:3];assert rgb==tuple(bytes.fromhex(l['settings']['colors'][0][1:])),(name,rgb)

def test_api_catalog_groups_and_saved_skin(server):
    _,c=server;config=c.req('/api/config');assert 'Lightning Veins' in config['families']['Game & showcase'];assert 'Stealth' in config['paletteGroups']['Classic'];assert '24K Gold' in config['paletteGroups']['Premium metals'];assert 'Blackout' in config['legacyPalettes'];assert 'Flecktarn' in config['legacyPatterns']
    s=config['signatures']['Gold Plated']['settings'];d=c.req('/api/library',{'action':'save','name':'Gold','settings':s});assert d['presets'][0]['settings']['finish']=='Polished Plating'
    assert Image.open(io.BytesIO(c.req('/api/pattern',{'settings':s,'size':96}))).size==(96,96)

def test_desktop_skin_patch(tmp_path):
    import pytest
    z=os.environ.get('DESKTOP_V100_ZIP')
    if not z:pytest.skip('Set DESKTOP_V100_ZIP')
    with zipfile.ZipFile(z) as f:f.extractall(tmp_path)
    root=tmp_path/'rebel_livery_studio_v1.0.0';patch=Path(__file__).resolve().parents[1]/'desktop_compat/install_patch.py'
    subprocess.run([sys.executable,str(patch),str(root)],check=True);subprocess.run([sys.executable,str(patch),str(root)],check=True)
    env={**os.environ,'PYTHONPATH':str(root)}
    for name in ('Gold Plated','Neon Overdrive'):
        script='from livery.catalog import SIGNATURES;from livery.engine import generate;import hashlib,sys;print(hashlib.sha256(generate((96,96),SIGNATURES[sys.argv[1]]["settings"]).tobytes()).hexdigest())'
        got=subprocess.check_output([sys.executable,'-c',script,name],cwd=root,env=env,text=True).strip()
        assert got==hashlib.sha256(generate((96,96),SIGNATURES[name]['settings']).tobytes()).hexdigest()
