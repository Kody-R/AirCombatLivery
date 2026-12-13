import io, json, base64, os, threading, urllib.request
from pathlib import Path
import numpy as np
from PIL import Image
import pytest
from livery.markings import artwork, INSIGNIA, project_decal, weather
from livery.advanced import Scene,bake
from livery.engine import GLB,encode
from test_advanced import fixture,layer

@pytest.mark.parametrize('kind',INSIGNIA)
def test_art(kind):
    a=artwork({'kind':kind});assert a.mode=='RGBA' and a.getchannel('A').getextrema()[1]==255
    assert artwork({'kind':kind}).tobytes()==a.tobytes()

def test_low_visibility():
    a=np.asarray(artwork({'kind':'British roundel','low':True,'fg':'#777777'}));assert np.max(np.ptp(a[:,:,:3].astype(int),axis=2))==0

def test_projection_and_mirror():
    xyz=np.array([[[.25,0,0],[-.25,0,0],[.25,-.08,0],[.25,0,.2]]]);normal=np.broadcast_to([0,1,0],xyz.shape).copy();im=Image.new('RGBA',(10,10),(200,40,10,180));spec={'point':[.25,0,0],'normal':[0,1,0],'right':[1,0,0],'width':.2,'depth':.02,'mirror':True};out=np.array(project_decal(im,xyz,normal,spec));assert out[0,:,3].tolist()==[180,180,0,0];normal[0,0]=[0,-1,0];assert np.array(project_decal(im,xyz,normal,spec))[0,0,3]==0
    with pytest.raises(ValueError):project_decal(im,xyz,normal,{**spec,'width':-1})

def test_layer_bake_preserves_alpha_and_geometry():
    m=fixture();sc=Scene(m);hit=sc.pick([-.5,3,-.5],[0,-1,0],0,[0],detail=True);assert hit is not None
    d={**hit,'right':[1,0,0],'width':.18,'depth':.015,'art':{'kind':'Japanese roundel'},'mirror':False};l=layer('#505050');l['decal']=d
    out,pr,_=bake(m,[layer('#505050'),l]);g=GLB(out);a=np.array(Image.open(io.BytesIO(pr[0][0])));assert np.any(a[:,:,0]>160);assert np.all(a[:,:,3]==200);assert g.doc['accessors']==m.doc['accessors'];assert g.doc['meshes'][1:]==m.doc['meshes'][1:];assert g.doc['asset']['extras']['license']=='test'
    assert out==bake(m,[layer('#505050'),l])[0]

def test_imported_decal():
    m=fixture();hit=Scene(m).pick([-.5,3,-.5],[0,-1,0],0,[0],True);l=layer('#555555');l['decal']={**hit,'right':[1,0,0],'width':.15,'image':'example'};_,pr,_=bake(m,[l],lambda v:Image.new('RGBA',(20,10),(0,255,0,255)) if v else None);a=np.array(Image.open(io.BytesIO(pr[0][0])));assert np.any(a[:,:,1]==255)

def test_wear():
    a=Image.new('RGBA',(64,64),(140,140,140,120));b=weather(a,a,{'stain':100,'seed':42});assert b.tobytes()!=a.tobytes();assert b.getchannel('A').tobytes()==a.getchannel('A').tobytes();assert b.tobytes()==weather(a,a,{'stain':100,'seed':42}).tobytes()

def test_marking_api():
    from livery.server import Server
    s=Server();threading.Thread(target=s.serve_forever,daemon=True).start()
    def post(path,data,typ='application/json'):
        with urllib.request.urlopen(urllib.request.Request(s.url.rstrip('/')+path,data=json.dumps(data).encode() if typ=='application/json' else data,headers={'Content-Type':typ}),timeout=30) as r:return json.loads(r.read())
    try:
        a=post('/api/marking',{'kind':'Solari crest'});assert base64.b64decode(a['png']).startswith(b'\x89PNG');m=fixture();info=post('/api/import',encode(m.doc,m.binary),'application/octet-stream');h=post('/api/decal-pick',{'sha256':info['sha256'],'material':0,'meshes':[0],'origin':[-.5,3,-.5],'direction':[0,-1,0]});assert h['hit']['normal']
    finally:s.shutdown();s.server_close()
