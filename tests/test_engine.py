import json,struct,io,os
from pathlib import Path
import numpy as np
import pytest
from PIL import Image
from livery.engine import GLB,encode,generate,composite,settings,PALETTES,PATTERNS,png

@pytest.fixture
def simple():
    im=png(Image.new('RGBA',(32,16),(120,120,120,150))); d={'asset':{'version':'2.0','extras':{'author':'Test','license':'Test license'}},'buffers':[{'byteLength':len(im)}],'bufferViews':[{'buffer':0,'byteLength':len(im)}],'images':[{'bufferView':0,'mimeType':'image/png'}],'textures':[{'source':0}],'materials':[{'name':'Airframe','pbrMetallicRoughness':{'baseColorTexture':{'index':0},'metallicRoughnessTexture':{'index':0}},'normalTexture':{'index':0}},{'name':'Glass','alphaMode':'BLEND'}],'meshes':[{'primitives':[{'material':0,'attributes':{'TEXCOORD_0':0}}]},{'primitives':[{'material':0,'attributes':{'TEXCOORD_0':0}}]},{'primitives':[{'material':1,'attributes':{'TEXCOORD_0':0}}]}],'nodes':[{'name':'Airframe','mesh':0},{'name':'Cockpit','mesh':1}]}; return GLB(encode(d,im))

@pytest.mark.parametrize('kind',PATTERNS)
def test_patterns(kind):
    s={'pattern':kind,'seed':4}; a=generate((80,64),s); b=generate((80,64),s); assert a.size==(80,64); assert a.tobytes()==b.tobytes(); assert len(a.getcolors(100000))>= (1 if kind=='Solid' else 2)

def test_seed(): assert generate((64,64),{'seed':1}).tobytes()!=generate((64,64),{'seed':2}).tobytes()
def test_mask_alpha():
    a=Image.new('RGBA',(10,10),(45,90,120,77)); p=Image.new('RGB',(10,10),'red'); assert composite(a,p,{},Image.new('L',(10,10),0)).tobytes()==a.tobytes(); assert composite(a,p,{}).getchannel('A').getextrema()==(77,77)
def test_opacity_zero():
    a=Image.new('RGBA',(8,8),(44,22,99,77)); assert composite(a,Image.new('RGB',a.size,'red'),{'opacity':0}).tobytes()==a.tobytes()
def test_split(simple):
    data,t,_=simple.paint(0,{'pattern':'Solid','colors':['#aa8844']},[0]); m=GLB(data); assert m.doc['meshes'][0]['primitives'][0]['material']==2; assert m.doc['meshes'][1:]==simple.doc['meshes'][1:]; assert m.doc['materials'][:2]==simple.doc['materials']; assert m.doc['materials'][2]['normalTexture']==simple.doc['materials'][0]['normalTexture']; assert m.binary.startswith(simple.binary); assert m.doc['asset']['extras']['license']=='Test license'; assert Image.open(io.BytesIO(t)).size==(32,16); assert m.image(1).getchannel('A').getextrema()==(150,150)
def test_all(simple):
    data,_,_=simple.paint(0,{}); m=GLB(data); assert len(m.doc['materials'])==2; assert m.doc['meshes']==simple.doc['meshes']; assert m.doc['materials'][1]==simple.doc['materials'][1]; assert m.doc['materials'][0]['pbrMetallicRoughness']['metallicRoughnessTexture']=={'index':0}
def test_reject(simple):
    with pytest.raises(ValueError): simple.paint(0,{},[])
    with pytest.raises(ValueError): simple.paint(0,{},[2])
    with pytest.raises(ValueError): GLB(b'bad')
    with pytest.raises(ValueError): settings({'colors':['bad']})
def test_resolution(simple):
    _,t,_=simple.paint(0,{'resolution':512}); assert Image.open(io.BytesIO(t)).size==(512,256)
def test_imported(simple):
    _,t,_=simple.paint(0,{'rotation':0,'detail':0},imported=Image.new('RGB',(5,5),'blue')); assert Image.open(io.BytesIO(t)).getpixel((0,0))==(0,0,255,150)
def test_real_f22():
    path=os.environ.get('F22_TEST_GLB');
    if not path: pytest.skip('Set F22_TEST_GLB to the original aircraft')
    m=GLB(Path(path).read_bytes()); assert len(m.doc['meshes'])==8; data,t,_=m.paint(0,{},[0]); out=GLB(data); assert out.doc['nodes']==m.doc['nodes']; assert out.doc['accessors']==m.doc['accessors']; assert out.doc['materials'][:4]==m.doc['materials']; assert out.doc['meshes'][1:]==m.doc['meshes'][1:]; assert out.binary.startswith(m.binary); assert out.doc['asset']['extras']['license']==m.doc['asset']['extras']['license']; assert Image.open(io.BytesIO(t)).size==(1024,1024)
