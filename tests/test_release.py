import io,json,hashlib,threading,zipfile,urllib.request
from pathlib import Path
import pytest
from livery.release import inspect_archive,quality_report
from livery.production import Production,run_job
from livery.fleet import Fleet
from livery.engine import encode,GLB
from test_production import setup
from test_fleet import wait
from test_advanced import fixture,layer
from livery.workspace import Workspace

def test_resume_completed_aircraft(tmp_path,monkeypatch):
    f,p,a,raw=setup(tmp_path);fac=f.put('factions',{'name':'Test'});sq=f.put('squadrons',{'name':'Two','faction':fac['id'],'roster':[{'asset':a['id']},{'asset':a['id']}]})
    # Interrupt immediately after the first durable checkpoint.
    original=f.update
    def interrupt(i,**kw):
        original(i,**kw)
        if kw.get('done')==1:f.events[i].set()
    monkeypatch.setattr(f,'update',interrupt)
    j=wait(f,p.submit({'mode':'fleet','squadron':sq['id'],'profile':{'resolution':512,'size':320,'angles':['left']}}));assert j['state']=='cancelled',j
    part=f.root/'checkpoints'/j['id']/'000.zip';assert part.is_file();stamp=part.stat().st_mtime_ns
    reopened=Fleet(tmp_path);seen=[];orig=reopened.update
    def track(i,**kw):
        if 'Reused checkpoint' in kw.get('message',''):seen.append(part.stat().st_mtime_ns)
        orig(i,**kw)
    monkeypatch.setattr(reopened,'update',track);done=wait(reopened,reopened.resume(j['id']));assert done['state']=='completed',done;assert seen==[stamp];assert not part.exists()
    with zipfile.ZipFile(reopened.object_path('job',j['id'])) as z:
        assert z.testzip() is None;m=json.loads(z.read('manifest.json'));assert len(m['aircraft'])==2;assert all('qualityAssurance' in x for x in m['aircraft']);assert len({x['serial'] for x in m['aircraft']})==2
    assert reopened.source(a['id'])==raw

def test_backup_stage_migration(tmp_path,monkeypatch):
    f,p,a,raw=setup(tmp_path/'old'/'fleet');w=Workspace(tmp_path/'old'/'workspace');d=hashlib.sha256(raw).hexdigest();r=w.save(raw,d,'Old model',[layer('#445566')]);p=Production(f,w);p.change('collection',{'name':'Old collection'});monkeypatch.setenv('REBEL_LIBRARY_PATH',str(tmp_path/'missing.json'));b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:p.backup(z)
    data=b.getvalue();report=inspect_archive(data);assert report['aircraft']==1;dest=tmp_path/'restored';inspect_archive(data,dest);assert Fleet(dest/'fleet').source(a['id'])==raw;assert Workspace(dest/'workspace').load(r['id'])['name']=='Old model';assert Production(Fleet(dest/'fleet')).state()['collections'];assert f.source(a['id'])==raw
    with pytest.raises(FileExistsError):inspect_archive(data,dest)

@pytest.mark.parametrize('name',['../outside','/absolute','fleet/../escape','C:/escape','fleet\\escape'])
def test_archive_paths(name):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:z.writestr(name,b'bad');z.writestr('fleet/catalog.json','{}')
    with pytest.raises(ValueError):inspect_archive(b.getvalue())

def test_quality_reference():
    g=fixture();raw=encode(g.doc,g.binary,g.other);r=quality_report(raw);assert r['valid'],r;g.doc['meshes'][0]['primitives'][0]['attributes']['POSITION']=9999;assert not quality_report(encode(g.doc,g.binary,g.other))['valid'];assert not quality_report(b'bad')['valid']

def test_release_http(tmp_path,monkeypatch):
    monkeypatch.setenv('REBEL_FLEET_PATH',str(tmp_path/'fleet'));monkeypatch.setenv('REBEL_WORKSPACE_PATH',str(tmp_path/'workspace'));from livery.server import Server
    s=Server();threading.Thread(target=s.serve_forever,daemon=True).start()
    try:
        for path in ['welcome.html','manual.html','production.html','fleet.html','graphics.html','release.css','release.js','sample_previews.png','']:
            assert urllib.request.urlopen(s.url+path).status==200
        assert json.load(urllib.request.urlopen(s.url+'api/release/state'))['version']=='1.0.0'
        req=urllib.request.Request(s.url+'api/release/schedule',data=b'{"hours":24}',headers={'Content-Type':'application/json'});assert json.load(urllib.request.urlopen(req))['backupHours']==24
    finally:s.shutdown();s.server_close()

def test_component_override_and_qa(tmp_path):
    f,p,a,raw=setup(tmp_path);s=p.change('save-livery',{'name':'Selective','request':{'settings':{'pattern':'Solid','colors':['#445566']},'componentOverrides':{a['id']:{'chosen':[[0,0]],'forward':'+Z'}}}});lid=next(iter(s['liveries']));j=wait(f,p.submit({'assets':[a['id']],'livery':lid,'profile':{'resolution':512,'size':320,'angles':['left']}}));assert j['state']=='completed',j
    with zipfile.ZipFile(f.object_path('job',j['id'])) as z:
        m=json.loads(z.read('manifest.json'))['aircraft'][0];assert m['componentOverride'];assert m['paintMaterials']==[0];assert m['qualityAssurance']['valid'],m['qualityAssurance']

def test_theme_persistence(tmp_path,monkeypatch):
    monkeypatch.setenv('REBEL_WORKSPACE_PATH',str(tmp_path/'workspace'));from livery.server import Server
    s=Server();s.release.theme('contrast');s.server_close();t=Server()
    try:assert t.release.state()['theme']=='contrast'
    finally:t.server_close()
