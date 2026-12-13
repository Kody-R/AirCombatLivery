import io,json
import numpy as np
import pytest
from PIL import Image
from livery.rendering import Preview,studio_radiance,studio_surface
from livery.engine import GLB
from mobile_design import DEFAULT_PREFS,DesignLibrary,preferences
from mobile_graphics import photo_options
from test_mobile import server
from test_mobile_design import setup
from test_mobile_graphics import job

def test_legacy_preferences_migrate(tmp_path):
    lib=DesignLibrary(tmp_path);d=lib.read();d['preferences']={k:d['preferences'][k] for k in ('fps','scale','battery','lowMemory','toolbar','panelExpanded')};d['preferences']['fps']=15;lib.path.write_text(json.dumps(d));m=lib.read()['preferences'];assert m['fps']==15 and m['environment']=='Studio' and m['bloom'] is False
    values={**m,'environment':'Dark showroom','bloom':True,'environmentRotation':90,'animateEffects':True};assert lib.change({'action':'preferences','value':values})['preferences']==values;assert lib.read()['preferences']==values
    for k,v in [('bloom','yes'),('environmentRotation',181),('environment','invalid'),('environmentStrength',float('nan')),('bloomThreshold',0)]:
        with pytest.raises(ValueError):preferences({**DEFAULT_PREFS,k:v})

def test_radiance_and_material_response():
    n=np.array([[-.62,.72,.3],[0,1,0],[1,0,0]],float);n/=np.linalg.norm(n,axis=1)[:,None]
    sharp=studio_radiance(n,.04,'studio');rough=studio_radiance(n,.9,'studio');assert sharp.max()>1 and np.ptp(sharp)>np.ptp(rough)
    assert not np.allclose(sharp,studio_radiance(n,.04,'studio',90));assert not np.allclose(sharp,studio_radiance(n,.04,'reflection'))
    a,b=studio_surface(n,np.array([0.,0,1]),{'pbrMetallicRoughness':{'metallicFactor':1,'roughnessFactor':.05}},'studio');c,d=studio_surface(n,np.array([0.,0,1]),{'pbrMetallicRoughness':{'metallicFactor':0,'roughnessFactor':.8}},'studio');assert not np.allclose(a,c) and np.isfinite(b).all()

def test_photo_controls_cache_and_alpha(server):
    s,c=server;raw,q=setup(c);opts=dict(kind='photo',view='three-quarter',studioLighting=True,reflectionStrength=.85,environmentRotation=0,photoBloom=.5,source='original');_,a=job(c,q,**opts);_,b=job(c,q,**{**opts,'environmentRotation':90});im=Image.open(io.BytesIO(a));other=Image.open(io.BytesIO(b));assert im.getchannel('A').tobytes()==other.getchannel('A').tobytes() and a!=b
    assert job(c,q,**opts)[1]==a and s.graphics.cache.hits>=1
    c.req('/api/effects/add',{'sha256':q['sha256'],'chosen':[[0,0]],'effect':{'preset':'Neon Circuit','emission':4,'selective':False}})
    _,base=job(c,q,**{**opts,'source':'current','environment':'showroom','photoBloom':0});_,glow=job(c,q,**{**opts,'source':'current','environment':'showroom','photoBloom':.9});assert base!=glow and Image.open(io.BytesIO(glow)).getchannel('A').getextrema()==(255,255);assert c.req('/api/source')==raw
    for k,v in [('studioLighting','yes'),('reflectionStrength',1.1),('environmentRotation',181),('photoBloom',-1)]:
        with pytest.raises(ValueError):photo_options({k:v},1024)
    saved={'size':256,'studioLighting':True,'environmentRotation':90,'photoBloom':.5};assert c.req('/api/graphics/library',{'action':'save','kind':'photos','name':'Reflection','value':saved})['photos'][0]['value']==saved
