import io,zipfile,json,os
import numpy as np
import pytest
from PIL import Image
from livery.catalog import CURATED,SIGNATURES,FINISHES
from livery.engine import GLB,generate,settings,PALETTES,PATTERNS
from livery.lab import BLENDS,NEW_PATTERNS,contact_sheet
from livery.advanced import Scene,bake,accessor
from livery.repack import repack
from livery.workflows import batch
from test_advanced import fixture,layer

def test_catalog():
    assert len(PATTERNS)==52 and len(NEW_PATTERNS)==44 and len(CURATED)==43 and len(SIGNATURES)==20 and len(FINISHES)==12
    assert len(PALETTES)==50
    for e in SIGNATURES.values():settings(e['settings'])

def test_distinct_generators():
    patterns=[generate((96,96),{'pattern':p,'rotation':0}).tobytes() for p in NEW_PATTERNS];assert len(set(patterns))==44

@pytest.mark.parametrize('mode',BLENDS)
def test_hybrid(mode):
    s={'pattern':'Topographic','secondary':'Hexagonal','secondary_colors':['#333333','#999999'],'secondary_weights':[2,1],'secondary_scale':25,'secondary_softness':30,'secondary_opacity':70,'blend':mode,'seed':2};a=generate((128,96),s);assert a.tobytes()==generate((128,96),s).tobytes();assert a.tobytes()!=generate((128,96),{**s,'secondary':'None'}).tobytes();assert a.tobytes()!=generate((128,96),{**s,'seed':3}).tobytes()

@pytest.mark.parametrize('key,val',[('contrast',35),('desaturation',80),('field_applied',60),('weathering',70),('gradient',90),('low_visibility',80),('directional_stretch',180),('complexity',90),('size_variation',80)])
def test_effect(key,val):
    s={'pattern':'Multiscale','rotation':0};assert generate((96,96),s).tobytes()!=generate((96,96),{**s,key:val}).tobytes()

@pytest.mark.parametrize('finish',list(FINISHES))
def test_finishes(finish):
    m=fixture();s={'pattern':'Solid','colors':['#777777'],'finish':finish};out,_,_=m.paint(0,s,[0]);d=GLB(out).doc;mat=d['materials'][d['meshes'][0]['primitives'][0]['material']];assert mat['pbrMetallicRoughness']['roughnessFactor']==FINISHES[finish][0];assert mat['normalTexture']==m.doc['materials'][0]['normalTexture']

def test_triplanar():
    m=fixture();l=layer('#bb9966');l['mode']='Triplanar';out,pr,r=bake(m,[l]);assert r[0]['covered_texels']>0;assert Image.open(io.BytesIO(pr[0][0])).getpixel((8,8))[:3]==(187,153,102);assert GLB(out).doc['nodes']==m.doc['nodes']

def test_repack_overlap():
    m=fixture(True);out,r=repack(m,0,[0],512);g=GLB(out);assert r['triangles']==2;assert g.doc['meshes'][1:]==m.doc['meshes'][1:];assert g.doc['nodes']==m.doc['nodes'];new=g.doc['meshes'][0]['primitives'][0];old=m.doc['meshes'][0]['primitives'][0];assert np.array_equal(accessor(g,new['attributes']['POSITION']),accessor(m,old['attributes']['POSITION']));assert np.array_equal(accessor(g,new['attributes']['TEXCOORD_0']),accessor(m,old['attributes']['TEXCOORD_0']));assert g.doc['materials'][r['material']]['normalTexture']==m.doc['materials'][0]['normalTexture'];_,_,report=Scene(g).raster(r['material'],[0],(512,512));assert report['overlap_texels']==0;out,pr,_=bake(g,[layer('#ff0000','Upper',mat=r['material']),layer('#0000ff','Lower',mat=r['material'])]);im=np.asarray(Image.open(io.BytesIO(pr[0][0])));assert np.any(np.all(im[:,:,:3]==[255,0,0],axis=2));assert np.any(np.all(im[:,:,:3]==[0,0,255],axis=2))

def test_batch_sheet():
    m=fixture();l=layer('#112233');variants=[{'name':'One','settings':{'colors':['#556677']}},{'name':'Two','settings':{'colors':['#998877']}}];z=zipfile.ZipFile(io.BytesIO(batch(m,[l],variants,lambda _:None)));manifest=json.loads(z.read('manifest.json'));assert len(manifest)==2;assert z.read(manifest[0]['file'])!=z.read(manifest[1]['file']);assert Image.open(io.BytesIO(z.read('contact-sheet.png'))).width==768

def test_bad_settings():
    for s in ({'secondary':'Bad'},{'secondary_weights':[1]},{'contrast':999},{'blend':'Bad'}):
        with pytest.raises(ValueError):settings(s)

def test_f22_repack():
    path=os.environ.get('F22_TEST_GLB')
    if not path:pytest.skip('Set F22_TEST_GLB')
    from pathlib import Path
    m=GLB(Path(path).read_bytes());out,r=repack(m,0,[0],2048);g=GLB(out);assert r['triangles']==26604;assert g.doc['meshes'][1:]==m.doc['meshes'][1:];assert g.doc['nodes']==m.doc['nodes'];_,_,report=Scene(g).raster(r['material'],[0],(1024,1024),padding=0);assert report['overlap_texels']==0

def test_lab_api(tmp_path,monkeypatch):
    import base64,threading,urllib.request
    import livery.server as srv
    monkeypatch.setattr(srv,'LIBRARY',tmp_path/'library.json')
    m=fixture(True);from livery.engine import encode
    server=srv.Server();threading.Thread(target=server.serve_forever,daemon=True).start()
    def call(path,data=None,typ='application/json'):
        body=None if data is None else json.dumps(data).encode() if typ=='application/json' else data
        with urllib.request.urlopen(urllib.request.Request(server.url.rstrip('/')+path,data=body,headers={'Content-Type':typ}),timeout=40) as r:return json.loads(r.read())
    try:
        c=call('/api/config');assert len(c['signatures'])==20 and len(c['blends'])==6
        e={'name':'Ghost Protocol','settings':SIGNATURES['Ghost Protocol']['settings']};assert Image.open(io.BytesIO(base64.b64decode(call('/api/pattern',{'settings':e['settings'],'size':64})['png']))).size==(64,64)
        assert Image.open(io.BytesIO(base64.b64decode(call('/api/sheet',{'entries':[e]})['png']))).height==222
        lib={'custom':[e],'favorites':['signature:Ghost Protocol']};assert call('/api/library',lib)['saved'];assert call('/api/library')==lib
        h=call('/api/import',encode(m.doc,m.binary),'application/octet-stream')['sha256'];ray={'origin':[-.5,3,-.5],'direction':[0,-1,0]};assert call('/api/pick-many',{'sha256':h,'material':0,'meshes':[0],'rays':[ray,ray]})['points'][0] is not None
        rr=call('/api/repack',{'sha256':h,'material':0,'meshes':[0],'resolution':512});assert rr['report']['triangles']==2
        z=call('/api/batch',{'sha256':h,'layers':[layer('#888888')],'variants':[e]});assert 'manifest.json' in zipfile.ZipFile(io.BytesIO(base64.b64decode(z['zip']))).namelist()
    finally:server.shutdown();server.server_close()
