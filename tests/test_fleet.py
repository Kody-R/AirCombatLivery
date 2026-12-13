import io,json,time,zipfile,threading,urllib.request,urllib.error
import numpy as np
import pytest
from PIL import Image
from test_advanced import fixture
from livery.engine import GLB,encode,generate
from livery.advanced import Scene,accessor
from livery.fleet import Fleet,build_layers,digest
from livery.rendering import Preview,sheet
from livery.charts import chart_repack,chart_groups,pack

def source():
    g=fixture(True);return encode(g.doc,g.binary)

def wait(f,j):
    for _ in range(400):
        r=f.snapshot()['jobs'][j['id']]
        if r['state'] not in ('queued','running','cancelling'):return r
        time.sleep(.05)
    raise AssertionError('job did not finish')

def setup(tmp_path):
    f=Fleet(tmp_path);a=f.import_asset(source(),'Test jet','Fighter',['test']);fac=f.put('factions',{'name':'Solari','colors':['#666666'],'camouflage':{'pattern':'Solid','colors':['#555555'],'detail':0}});z=f.put('zones',{'name':'Test airframe','target':{'material':0,'meshes':[0],'forward':'+Z'}});sq=f.put('squadrons',{'name':'14th','faction':fac['id'],'tail':'SL','serialPrefix':'26-','roster':[{'asset':a['id']},{'asset':a['id']}],'zone':z['id'],'camouflage':{'resolution':512}});return f,a,fac,z,sq

def test_catalog_original_and_dedup(tmp_path):
    f,a,*_=setup(tmp_path);assert f.source(a['id'])==source();assert f.import_asset(source(),'Duplicate')['id']==a['id'];assert len(f.snapshot()['assets'])==1;assert Image.open(f.object_path('thumb',a['id'])).mode=='RGBA';f.put('assets',{'id':a['id'],'name':'Renamed','tags':['fighter']});assert Fleet(tmp_path).snapshot()['assets'][a['id']]['name']=='Renamed';assert f.source(a['id'])==source()

def test_variants(tmp_path):
    f,a,*_=setup(tmp_path);v=f.save_variant(a['id'],source(),'Variant');assert f.object_path('variant',v['id']).read_bytes()==source();assert v['asset']==a['id'];f.delete_variant(v['id']);assert f.source(a['id'])==source();assert not f.snapshot()['variants']

def test_serials(tmp_path):
    f,a,fac,z,sq=setup(tmp_path);assert [m['serial'] for m in sq['roster']]==['26-0001','26-0002'];sq['roster'].append({'asset':a['id']});sq=f.put('squadrons',sq);assert sq['roster'][-1]['serial']=='26-0003';assert all(m['tail']=='SL' for m in sq['roster']);sq['roster'][1]['serial']=sq['roster'][0]['serial'];with_error=False
    with pytest.raises(ValueError):f.put('squadrons',sq)

def test_render_and_sheet():
    g=fixture();r=Preview(g);a=r.render('top',160);assert a.getbbox() and a.getchannel('A').getextrema()==(0,255);assert r.render('left',160).tobytes()!=a.tobytes();photo=Image.new('RGB',(50,50),'red');b=r.render('top',160,environment='photo',photo=photo);assert b.getpixel((0,0))==(255,0,0,255);assert sheet([('Test',a,'6 triangles')]).size==(320,312)

def test_template_substitution(tmp_path):
    f,a,fac,z,sq=setup(tmp_path);t=f.put('templates',{'name':'Tail', 'decals':[{'art':{'kind':'Tail code','text':'{tail} {serial}'},'point':[0,0,0],'normal':[0,1,0],'right':[1,0,0]}]});sq['template']=t['id'];req={'squadronRecord':sq,'factionRecord':fac,'zones':f.snapshot()['zones'],'templates':f.snapshot()['templates']};ls,opt=build_layers(GLB(source()),a,sq['roster'][0],req);assert ls[-1]['decal']['art']['text']=='SL 26-0001';assert ls[0]['meshes']==[0]

def test_fleet_zip_and_cache(tmp_path):
    f,a,fac,z,sq=setup(tmp_path);j=wait(f,f.submit({'kind':'fleet','squadron':sq['id']}));assert j['state']=='completed',j;assert j['done']==2;assert f.source(a['id'])==source();with_zip=f.object_path('job',j['id']);
    with zipfile.ZipFile(with_zip) as z:
        m=json.loads(z.read('manifest.json'));assert len(m['aircraft'])==2;assert len([x for x in z.namelist() if x.endswith('.glb')])==2;assert 'contact-sheet.png' in z.namelist();assert GLB(z.read(m['aircraft'][0]['file'])).doc['asset']['extras']['license']=='test';assert GLB(z.read(m['aircraft'][0]['file'])).doc['asset']['extras']['rebelFleet']['serial']=='26-0001';assert GLB(z.read(m['aircraft'][1]['file'])).doc['asset']['extras']['rebelFleet']['serial']=='26-0002';assert m['aircraft'][0]['sha256']!=m['aircraft'][1]['sha256']
    cache=list((tmp_path/'cache').glob('*.zip'));assert cache;j2=wait(f,f.submit({'kind':'fleet','squadron':sq['id']}));assert j2['state']=='completed';assert list((tmp_path/'cache').glob('*.zip'))==cache

def test_render_package(tmp_path):
    f,a,*_=setup(tmp_path);j=wait(f,f.submit({'kind':'renders','members':[{'id':a['id']}],'angles':['top','left'],'turntable':3,'size':128,'environment':'hangar','includeGLB':False}));assert j['state']=='completed',j
    with zipfile.ZipFile(f.object_path('job',j['id'])) as z:
        assert len([n for n in z.namelist() if 'turntable/' in n])==3;assert any(n.endswith('-top.png') for n in z.namelist());assert not any(n.endswith('.glb') for n in z.namelist())

def test_cancel_and_recovery(tmp_path):
    f,a,*_=setup(tmp_path);ev=threading.Event();original=f._run
    def slow(i,req,stop):ev.wait(2);return original(i,req,stop)
    f._run=slow;j=f.submit({'kind':'renders','members':[{'id':a['id']}]});f.cancel(j['id']);ev.set();assert wait(f,j)['state']=='cancelled';f.recover({'version':2,'layers':[]});assert Fleet(tmp_path).recover()['version']==2

def test_interrupted(tmp_path):
    f=Fleet(tmp_path);f.db['jobs']['x']={'state':'running'};f.save();assert Fleet(tmp_path).snapshot()['jobs']['x']['state']=='interrupted'

def test_chart_repack():
    g=fixture(True);out,r=chart_repack(g,0,[0],512,fallback=False);assert r['charts']==2;assert r['method']=='UV chart shelf atlas';assert r['validation']['overlap_texels']==0;new=GLB(out);assert new.doc['meshes'][1:]==g.doc['meshes'][1:];assert new.doc['materials'][r['material']]['normalTexture']==g.doc['materials'][0]['normalTexture'];assert np.array_equal(accessor(new,new.doc['meshes'][0]['primitives'][0]['attributes']['POSITION']),accessor(g,g.doc['meshes'][0]['primitives'][0]['attributes']['POSITION']))

def test_chart_groups():
    p=np.array([[0,0,0],[1,0,0],[1,1,0],[0,1,0]]);uv=p[:,:2];assert len(chart_groups(p,uv,np.array([[0,1,2],[0,2,3]])))==1;assert len(pack([(1,1),(.5,.5)],512))==2

def test_cache_copy():
    s={'pattern':'Solid','colors':['#112233']};a=generate((64,64),s);a.putpixel((0,0),(0,0,0));assert generate((64,64),s).getpixel((0,0))==(17,34,51)

def test_fleet_api(tmp_path,monkeypatch):
    monkeypatch.setenv('REBEL_FLEET_PATH',str(tmp_path));from livery.server import Server
    s=Server();threading.Thread(target=s.serve_forever,daemon=True).start()
    def call(path,data=None,typ='application/json'):
        body=None if data is None else json.dumps(data).encode() if typ=='application/json' else data
        with urllib.request.urlopen(urllib.request.Request(s.url.rstrip('/')+path,data=body,headers={'Content-Type':typ} if body is not None else {}),timeout=30) as r:return r.read()
    try:
        assert b'FLEET COMMAND' in call('/fleet.html');a=json.loads(call('/api/fleet/import?name=Test.glb',source(),'application/octet-stream'));assert call('/api/fleet/asset/'+a['id'])==source();assert a['id'] in json.loads(call('/api/fleet/catalog'))['assets'];assert b'REBEL' in call('/?asset='+a['id']);assert json.loads(call('/api/fleet/recovery',{'version':2}))['saved'];assert json.loads(call('/api/fleet/recovery'))['project']['version']==2
    finally:s.shutdown();s.server_close()

def test_anchor_pick():
    from livery.fleet import place_anchor
    g=fixture();hit=place_anchor(Scene(g),0,[0],'+Z','upper-left-wing');assert len(hit['point'])==3;assert abs(np.dot(hit['normal'],hit['right']))<1e-6
    with pytest.raises(ValueError):place_anchor(Scene(g),0,[0],'+Z','not-a-zone')

def test_custom_emblem_styles():
    from livery.markings import artwork
    a=artwork({'kind':'Custom emblem','shape':'Diamond','symbol':'Compass','text':'14TH'});b=artwork({'kind':'Custom emblem','shape':'Shield','symbol':'Wings','text':'14TH'});assert a.getbbox() and b.getbbox() and a.tobytes()!=b.tobytes()
