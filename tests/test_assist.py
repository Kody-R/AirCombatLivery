import hashlib, io, json, threading, urllib.request
from PIL import Image
import pytest
from livery.engine import GLB, encode
from livery.advanced import bake
from livery.assist import inspect, select, diagnostics, plan, designs, highlight, preview, Profiles
from livery.workspace import validate_export
from test_advanced import fixture

def named():
    g=fixture();g.doc['meshes'][0]['name']='Airframe';g.doc['meshes'][1]['name']='Radome';g.doc['meshes'][2]['name']='Wing';return g

def req(g):
    r=inspect(g);return r,{'chosen':[[x['material'],x['mesh']] for x in r['surfaces'] if x['suggested']],'settings':designs()[0]['settings'],'resolution':512}

def test_multi_targets_and_protection():
    g=named();r,q=req(g);assert select(r,q['chosen'])=={0:[0],1:[2]};assert next(x for x in r['surfaces'] if x['mesh']==1)['protected'];p=plan(g,r,q);assert len(p['layers'])==2
    with pytest.raises(ValueError):select(r,[[0,1]])
    raw=encode(g.doc,g.binary,g.other);out,_,_=bake(g,p['layers']);assert validate_export(GLB(out),g)['valid'];assert GLB(out).doc['meshes'][1]==g.doc['meshes'][1];assert raw==encode(g.doc,g.binary,g.other)

def test_zones():
    g=named();r,q=req(g);p=plan(g,r,{**q,'zone':'Upper/lower'});assert [l['zone'] for l in p['layers']]==['Upper','Lower']*2;assert plan(g,r,{**q,'zone':'Wing'})['layers'][0]['meshes']==[2]
    with pytest.raises(ValueError):plan(g,r,{**q,'zone':'Tail'})

def test_designs_seed():
    assert len(designs())==16;assert designs(42)==designs(42);assert designs(42)!=designs(43)

def test_diagnostics_and_missing():
    g=named();r,q=req(g);d=diagnostics(g,r,q['chosen']);assert d['grade']=='A' and len(d['groups'])==2 and 0<d['selectedAreaPercent']<100
    g.doc['materials'][0]['normalTexture']={'index':1000};assert inspect(g)['missingTextures'][0]['map']=='normal'

def test_highlight_preview():
    g=named();r,q=req(g);p=plan(g,r,q);im=Image.open(io.BytesIO(highlight(g,select(r,q['chosen']),r['forward'])));assert im.size==(480,360);v=preview(g,p['layers'],r['forward']);assert v['validation']['valid'] and v['resolution']==512

def test_profile_persistence(tmp_path):
    g=named();r,q=req(g);h=hashlib.sha256(encode(g.doc,g.binary,g.other)).hexdigest();a=Profiles(tmp_path).save(h,'Example',q);assert Profiles(tmp_path).list()==[a];assert Profiles(tmp_path).save(h,'Example',q)==a

def test_api(tmp_path,monkeypatch):
    from livery.server import Server
    monkeypatch.setenv('REBEL_WORKSPACE_PATH',str(tmp_path));server=Server();threading.Thread(target=server.serve_forever,daemon=True).start()
    def call(path,obj,raw=False):
        request=urllib.request.Request(server.url+'api/'+path,data=obj if raw else json.dumps(obj).encode(),headers={'Content-Type':'application/octet-stream' if raw else 'application/json'});return json.load(urllib.request.urlopen(request))
    try:
        g=named();i=call('import',encode(g.doc,g.binary,g.other),True);r=call('assist/analyze',{'sha256':i['sha256']});q={'sha256':i['sha256'],'chosen':[[x['material'],x['mesh']] for x in r['surfaces'] if x['suggested']],'settings':designs()[0]['settings'],'resolution':512};assert len(call('assist/plan',q)['layers'])==2;assert call('assist/profile-save',q)['sha256']==i['sha256'];assert len(call('assist/profiles',{}))==1
    finally:server.shutdown();server.server_close()

def test_f22_assistance_real():
    import os
    from pathlib import Path
    path=os.environ.get('F22_TEST_GLB')
    if not path:pytest.skip('Set F22_TEST_GLB')
    raw=Path(path).read_bytes();g=GLB(raw);r,q=req(g);assert r['forward']=='+X' and q['chosen']==[[0,0]] and r['resolution']==2048
    d=diagnostics(g,r,q['chosen']);assert 17<d['groups'][0]['overlapPercent']<20
    p=plan(g,r,{**q,'markings':True,'tail':'RF','serial':'26-0001','projection':'Top','resolution':1024});assert len(p['placements'])==4
    out,_,reports=bake(g,p['layers']);assert all(d['painted_texels']>0 for d in reports[0]['decals']);assert validate_export(GLB(out),g)['valid'];assert Path(path).read_bytes()==raw
