import json,zipfile,threading,urllib.request
from PIL import Image
import pytest
from livery.production import Production,profile,optimize_glb,contact
from livery.fleet import Fleet
from livery.engine import GLB,encode
from test_assist import named
from test_fleet import wait

def setup(tmp_path):
    f=Fleet(tmp_path);g=named();raw=encode(g.doc,g.binary,g.other);a=f.import_asset(raw,'Multi-material aircraft');return f,Production(f),a,raw

def test_collections_favorites(tmp_path):
    f,p,a,raw=setup(tmp_path);s=p.change('collection',{'name':'Fighters'});c=next(iter(s['collections']));p.change('move',{'asset':a['id'],'collection':c});p.change('favorite',{'id':a['id']});q=Production(Fleet(tmp_path));assert q.state()['membership'][a['id']]==c;assert a['id'] in q.state()['favorites'];assert f.source(a['id'])==raw

def test_profiles_livery_revisions(tmp_path):
    f,p,a,raw=setup(tmp_path);s=p.change('save-livery',{'name':'Gray','request':{'settings':{'pattern':'Solid','colors':['#555555']}}});i=next(iter(s['liveries']));s=p.change('save-livery',{'id':i,'name':'Gray 2','request':s['liveries'][i]['request']});assert s['liveries'][i]['revisions'][0]['name']=='Gray';assert p.change('save-profile',{'name':'Export'})['profiles'];assert p.change('save-camera',{'name':'Photo'})['cameras']
    with pytest.raises(ValueError):profile({'naming':'{aircraft.__class__}'})

def test_multi_material_production(tmp_path):
    f,p,a,raw=setup(tmp_path);s=p.change('save-livery',{'name':'Gray','request':{'settings':{'pattern':'Solid','colors':['#555555']}}});i=next(iter(s['liveries']));j=wait(f,p.submit({'assets':[a['id']],'livery':i,'profile':{'resolution':512,'size':320,'angles':['top'],'columns':2,'naming':'{aircraft}-{serial}'}}));assert j['state']=='completed',j
    with zipfile.ZipFile(f.object_path('job',j['id'])) as z:
        m=json.loads(z.read('manifest.json'))['aircraft'][0];assert m['paintMaterials']==[0,1];assert m['file'] in z.namelist();assert GLB(z.read(m['file'])).doc['meshes'][1]==GLB(raw).doc['meshes'][1];assert 'catalog.png' in z.namelist();assert any(n.endswith('-profile.png') for n in z.namelist())
    assert f.source(a['id'])==raw

def test_scan_restart_and_thumbs(tmp_path):
    f,p,a,raw=setup(tmp_path);j=wait(f,p.submit({'mode':'scan','assets':[a['id']]}));assert j['state']=='completed',j
    with zipfile.ZipFile(f.object_path('job',j['id'])) as z:assert json.loads(z.read('manifest.json'))['aircraft'][0]['grade']=='A'
    j2=wait(f,f.submit(j['request']));assert j2['state']=='completed';j3=wait(f,p.submit({'mode':'thumbs','assets':[a['id']]}));assert j3['state']=='completed',j3

def test_optimizer_and_contact(tmp_path):
    f,p,a,raw=setup(tmp_path);o=optimize_glb(raw);assert len(o)<=len(raw);g,h=GLB(raw),GLB(o);assert g.doc['accessors']==h.doc['accessors'];assert all(g.image(i).tobytes()==h.image(i).tobytes() for i in range(len(g.doc['images'])));assert contact([('A',Image.new('RGBA',(100,100)),'detail')]*4,2).size==(640,560)

def test_api(tmp_path,monkeypatch):
    monkeypatch.setenv('REBEL_FLEET_PATH',str(tmp_path));from livery.server import Server
    s=Server();threading.Thread(target=s.serve_forever,daemon=True).start()
    try:
        assert b'Production Studio' in urllib.request.urlopen(s.url+'production.html').read();r=json.load(urllib.request.urlopen(s.url+'api/production/state'));assert 'designs' in r;req=urllib.request.Request(s.url+'api/production/collection',data=b'{"name":"Test"}',headers={'Content-Type':'application/json'});assert json.load(urllib.request.urlopen(req))['collections']
    finally:s.shutdown();s.server_close()

def test_backup_and_recovery(tmp_path,monkeypatch):
    f,p,a,raw=setup(tmp_path);monkeypatch.setenv('REBEL_WORKSPACE_PATH',str(tmp_path/'workspace'));monkeypatch.setenv('REBEL_LIBRARY_PATH',str(tmp_path/'missing.json'));j=wait(f,p.submit({'mode':'backup'}));assert j['state']=='completed',j
    with zipfile.ZipFile(f.object_path('job',j['id'])) as z:assert z.read('fleet/originals/'+a['id']+'.glb')==raw and 'fleet/catalog.json' in z.namelist() and 'RESTORE.txt' in z.namelist()
    f.db['jobs']['interrupted-example']={'state':'running','kind':'production','request':{'kind':'production','members':[{'id':a['id']}]}};f.save();assert Fleet(tmp_path).snapshot()['jobs']['interrupted-example']['state']=='interrupted'

def test_lossless_recompression(tmp_path):
    from livery.engine import GLB,encode
    import copy,io
    g=named();d=copy.deepcopy(g.doc);im=g.image(0);b=io.BytesIO();im.save(b,format='PNG',compress_level=0);rawdata=b.getvalue();old=g.binary;offset=len(old);binary=old+rawdata;d['bufferViews'].append({'buffer':0,'byteOffset':offset,'byteLength':len(rawdata)});d['images'][0]['bufferView']=len(d['bufferViews'])-1;d['buffers'][0]['byteLength']=len(binary);raw=encode(d,binary,g.other);out=optimize_glb(raw);assert len(out)<len(raw);assert GLB(out).image(0).tobytes()==im.tobytes()

def test_fleet_production(tmp_path):
    f,p,a,raw=setup(tmp_path);fac=f.put('factions',{'name':'Solari','camouflage':{'pattern':'Solid','colors':['#777777']}});sq=f.put('squadrons',{'name':'Test squadron','faction':fac['id'],'roster':[{'asset':a['id']},{'asset':a['id']}]});j=wait(f,p.submit({'mode':'fleet','squadron':sq['id'],'profile':{'resolution':512,'size':320,'angles':['left']}}));assert j['state']=='completed',j
    with zipfile.ZipFile(f.object_path('job',j['id'])) as z:
        m=json.loads(z.read('manifest.json'));assert m['consistency']['styleConsistent'] and not m['consistency']['duplicateSerials'];assert all(x['paintMaterials']==[0,1] for x in m['aircraft']);assert GLB(z.read(m['aircraft'][0]['file'])).doc['asset']['extras']['rebelFleet']['serial']=='26-0001';assert j['benchmark']['aircraft']==2
