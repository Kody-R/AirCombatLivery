import base64, hashlib, io, json, os, urllib.error
from pathlib import Path
import numpy as np
import pytest
from PIL import Image
from test_mobile import server
from test_mobile_design import setup
from test_assist import named
from livery.advanced import bake, Scene
from livery.engine import GLB, encode, png
from livery.markings import INSIGNIA, weather
from livery.workspace import validate_export
from mobile_livery import ArtworkLibrary, decal_layers, wear_layers, placement, WEAR_KEYS, WEAR_PRESETS
from mobile_server import MobileServer, mobile_decode, project_decode, artwork_budget

def ray(q, z=-.5):
    return {**q,'origin':[-.5,3,z],'direction':[0,-1,0],'right':[1,0,0],'forward':'+Z','art':{'kind':'Japanese roundel'},'width':.12}

def test_marking_gallery_all(server):
    s,c=server;conf=c.req('/api/config');assert conf['markings']==INSIGNIA and len(conf['markingCategories'])==39
    for kind in INSIGNIA:
        im=Image.open(io.BytesIO(c.req('/api/marking/preview',{'kind':kind,'text':'RF'})));assert im.mode=='RGBA' and im.getchannel('A').getbbox()
    assert len(conf['wearPresets'])==6

def test_artwork_library_and_packages(server):
    s,c=server;raw=png(Image.new('RGBA',(32,16),(10,200,80,190)));a=c.req('/api/artwork/upload',raw,True,headers={'X-Artwork-Name':'Test.png'});id=a['id']
    assert c.req('/api/artwork/upload',raw,True)['id']==id
    assert c.req('/api/artwork/image/'+id)==raw
    assert c.req('/api/artwork',{'action':'favorite','id':id})['favorites']==[id]
    p={'action':'package-save','name':'Flight','entries':[{'artwork':id,'anchor':'upper-left-wing','rotation':30},{'art':{'kind':'Tail code','text':'RF'},'anchor':'tail-left'}]}
    assert len(c.req('/api/artwork',p)['packages'][0]['entries'])==2
    assert ArtworkLibrary(s.root).read()['favorites']==[id]
    for invalid in [b'not PNG',png(Image.new('RGBA',(1025,1),(1,2,3,255))),png(Image.new('RGBA',(20,20)))]:
        with pytest.raises(urllib.error.HTTPError):c.req('/api/artwork/upload',invalid,True)
    assert c.req('/api/artwork',{'action':'delete','id':id})['packages']==[]

def test_manual_decal_protection_and_roundtrip(server):
    s,c=server;raw,q=setup(c);r=c.req('/api/apply',q);request=ray(q)
    hit=c.req('/api/decal/pick',request);assert (hit['material'],hit['mesh'])==(0,0)
    with pytest.raises(urllib.error.HTTPError):c.req('/api/decal/pick',ray(q,3.5))
    with pytest.raises(urllib.error.HTTPError):c.req('/api/decal/add',{**request,'width':10})
    r=c.req('/api/decal/add',request);assert len(r['layers'])==3;assert r['layers'][-1]['decal']['art']['kind']=='Japanese roundel'
    j=c.req('/api/bake',{'sha256':q['sha256']});done=c.done(j['id']);assert done['state']=='done',done
    result=c.req('/api/download/job/'+j['id']);assert validate_export(GLB(result),GLB(raw))['valid'];assert GLB(result).doc['meshes'][1]==GLB(raw).doc['meshes'][1]
    report=json.loads(s.queue.result(j['id']));assert any(d['painted_texels']>0 for g in report['reports'] for d in g.get('decals',[]))
    thumb=c.req('/api/project/thumbnail',{'sha256':q['sha256'],'id':j['id']});assert any(x['thumbnail'] for x in thumb['revisions'] if x['id']==r['revision'])
    assert c.req('/api/project/thumb/'+r['revision']).startswith(b'\x89PNG')
    project=c.req('/api/download/project/'+r['revision']);assert project_decode(json.dumps(project).encode())[0]==raw;assert c.req('/api/project/import',json.dumps(project).encode(),True)['layers']==r['layers']
    assert c.req('/api/source')==raw

def test_imported_png_embedded_after_library_delete(server):
    s,c=server;raw,q=setup(c);a=c.req('/api/artwork/upload',png(Image.new('RGBA',(32,16),(10,200,80,190))),True);request=ray(q);request['artwork']=a['id'];r=c.req('/api/decal/add',request);image=r['layers'][0]['decal']['image'];assert mobile_decode(image).size==(32,16)
    c.req('/api/artwork',{'action':'delete','id':a['id']});assert c.req('/api/state')['layers'][0]['decal']['image']==image
    r=c.req('/api/history',{'sha256':q['sha256'],'action':'undo'});assert not r['layers'];r=c.req('/api/history',{'sha256':q['sha256'],'action':'redo'});assert r['layers'][0]['decal']['image']==image

def test_independent_weather_and_recovery(server):
    s,c=server;raw,q=setup(c);base=c.req('/api/apply',q);wear=dict(zip(WEAR_KEYS,WEAR_PRESETS['Heavy service']));r=c.req('/api/weather/add',{**q,'wear':wear,'opacity':80,'seed':123});assert len(r['layers'])==4 and all(x['wearOnly'] for x in r['layers'][2:])
    g=GLB(raw);a,_,_=bake(g,base['layers'],mobile_decode);b,_,_=bake(g,r['layers'],mobile_decode);assert a!=b;assert validate_export(GLB(b),g)['valid'];assert GLB(b).doc['meshes'][1]==g.doc['meshes'][1]
    assert c.req('/api/weather/preview',{'wear':wear}).startswith(b'\x89PNG')
    s2=MobileServer(s.root,s.web,4096,2000)
    try:s2.recover();assert s2.layers==r['layers'];assert s2.raw==raw
    finally:s2.server_close()
    with pytest.raises(urllib.error.HTTPError):c.req('/api/weather/add',{**q,'chosen':[[0,1]],'wear':wear})

def test_wear_effects_and_alpha():
    a=Image.new('RGBA',(64,64),(100,120,140,150));none=weather(a,a,{});assert none.tobytes()==a.tobytes()
    for k in ('fade','grime','scratches','stain'):
        b=weather(a,a,{k:100,'seed':8});assert b.tobytes()!=a.tobytes();assert b.getchannel('A').tobytes()==a.getchannel('A').tobytes();assert b.tobytes()==weather(a,a,{k:100,'seed':8}).tobytes()
    with pytest.raises(ValueError):weather(a,a,{'fade':101})

def test_mirror_rejects_missing_surface(server):
    s,c=server;raw,q=setup(c);r=ray(q,.1);r['mirror']=True
    with pytest.raises(urllib.error.HTTPError):c.req('/api/decal/add',r)
    assert not c.req('/api/state')['layers']
    good=ray(q);good['mirror']=True;assert len(c.req('/api/decal/add',good)['layers'])==2

def test_memory_budget():
    with pytest.raises(ValueError):artwork_budget([{'decal':{'image':'x'*(5*1024**2)}}]*2)

def test_real_f22_decal_and_weather(server):
    path=os.environ.get('F22_TEST_GLB')
    if not path:pytest.skip('Set F22_TEST_GLB for actual aircraft check')
    s,c=server;raw=Path(path).read_bytes();r=c.req('/api/import',raw,True);q={'sha256':r['sha256'],'chosen':[[0,0]],'forward':'+X','settings':{'pattern':'Solid','colors':['#8394a4']},'projection':'UV'};c.req('/api/apply',q)
    request={**q,'anchor':'upper-left-wing','art':{'kind':'Compass shield','text':'RF','low':True},'width':.12}
    r=c.req('/api/decal/add',request);r=c.req('/api/weather/add',{**q,'wear':{'fade':20,'grime':20,'stain':15},'opacity':70});assert r['layers'][-1]['wearOnly']
    j=c.req('/api/bake',{'sha256':q['sha256']});done=c.done(j['id']);assert done['state']=='done',done
    output=GLB(c.req('/api/download/job/'+j['id']));assert validate_export(output,GLB(raw))['valid'];assert output.doc['meshes'][1:]==GLB(raw).doc['meshes'][1:];assert Path(path).read_bytes()==raw
    assert any(d['painted_texels']>0 for g in json.loads(s.queue.result(j['id']))['reports'] for d in g.get('decals',[]))

def test_decal_and_weather_layer_updates(server):
    s,c=server;raw,q=setup(c);r=c.req('/api/decal/add',ray(q));sha=q['sha256'];original=r['layers'][0]['decal']['point']
    r=c.req('/api/layers',{'sha256':sha,'action':'decal-transform','index':0,'width':.18,'rotation':45});assert r['layers'][0]['decal']['width']==.18 and r['layers'][0]['decal']['point']==original
    r=c.req('/api/weather/add',{**q,'chosen':[[0,0]],'wear':{'fade':20}});r=c.req('/api/layers',{'sha256':sha,'action':'weather-values','index':1,'wear':{'fade':60,'grime':25}});assert r['layers'][1]['wear']['fade']==60
    with pytest.raises(urllib.error.HTTPError):c.req('/api/layers',{'sha256':sha,'action':'decal-transform','index':0,'width':10,'rotation':45})

def test_tiled_decal_cancellation():
    from livery.markings import project_decal
    xyz=np.zeros((300,10,3));normals=np.broadcast_to([0,1,0],xyz.shape).copy();art=Image.new('RGBA',(10,10),(20,40,60,255));spec={'point':[0,0,0],'normal':[0,1,0],'right':[1,0,0]};calls=[]
    out=project_decal(art,xyz,normals,spec,checkpoint=lambda:calls.append(1));assert len(calls)==3 and out.getchannel('A').getextrema()==(255,255)
    def cancel():raise RuntimeError('cancelled')
    with pytest.raises(RuntimeError,match='cancelled'):project_decal(art,xyz,normals,spec,checkpoint=cancel)

def test_desktop_compat_patch(tmp_path):
    # This optional test uses the genuine desktop source archive, not a synthetic replacement.
    import zipfile, subprocess, sys
    zpath=os.environ.get('DESKTOP_V100_ZIP')
    if not zpath:pytest.skip('Set DESKTOP_V100_ZIP for desktop compatibility patch verification')
    root=Path(__file__).resolve().parents[1];z=zipfile.ZipFile(zpath);z.extractall(tmp_path);desktop=tmp_path/'rebel_livery_studio_v1.0.0'
    patch=root/'desktop_compat/install_patch.py';subprocess.run([sys.executable,str(patch),str(desktop)],check=True)
    g=named();raw=encode(g.doc,g.binary,g.other);report=__import__('livery.assist',fromlist=['inspect']).inspect(g);library=ArtworkLibrary(tmp_path)
    decal=decal_layers(g,report,ray({'chosen':[[0,0]]}),library,512);wear=wear_layers(report,{'chosen':[[0,0]],'wear':{'fade':30,'grime':20,'scratches':10}},512)
    p={'version':2,'name':'Interchange','sha256':hashlib.sha256(raw).hexdigest(),'source':'data:application/octet-stream;base64,'+base64.b64encode(raw).decode(),'layers':decal+wear};project=tmp_path/'sample.livery';project.write_text(json.dumps(p));out=tmp_path/'desktop.glb'
    cmd='''import base64,json,sys\nfrom livery.engine import GLB\nfrom livery.advanced import bake\np=json.load(open(sys.argv[1]));raw=base64.b64decode(p['source'].split(',',1)[1]);out,*_=bake(GLB(raw),p['layers']);open(sys.argv[2],'wb').write(out)'''
    subprocess.run([sys.executable,'-c',cmd,str(project),str(out)],cwd=desktop,check=True);assert validate_export(GLB(out.read_bytes()),g)['valid'];assert (desktop/'livery/advanced.py.v100-backup').exists()
    # Patched desktop and mobile agree for this fixture (SciPy may differ at padded ties on other models).
    local=bake(g,p['layers'])[0];a=GLB(local);b=GLB(out.read_bytes());assert a.doc['meshes']==b.doc['meshes'];assert a.image(len(a.doc['images'])-1).tobytes()==b.image(len(b.doc['images'])-1).tobytes()
