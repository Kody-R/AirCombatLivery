import base64, hashlib, io, json, os, shutil, subprocess, threading, urllib.request, urllib.error
from pathlib import Path
from html.parser import HTMLParser
import pytest
from PIL import Image
from livery.workspace import Workspace, analyze, preflight, highlight
from livery.server import Server
from livery.engine import GLB, encode
from livery.advanced import bake
from test_advanced import fixture, layer
ROOT=Path(__file__).resolve().parents[1]

def raw(g):return encode(g.doc,g.binary,g.other)

def test_recommend_protected_and_missing_uv():
    g=fixture();g.doc['meshes'][0]['name']='Airframe';g.doc['meshes'][1]['name']='Cockpit';g.doc['meshes'][2]['name']='Wing';g.doc['meshes'][2]['primitives'][0]['attributes'].pop('TEXCOORD_0');r=analyze(g);by={i['mesh']:i for i in r['surfaces']};assert by[0]['suggested'] and by[1]['protected'] and not by[1]['suggested'] and not by[2]['eligible'];assert r['forward'] in ('+X','+Z')

def test_preflight_resolution_and_memory():
    g=fixture();l=layer('#567890');assert preflight(g,[l],8192)['errors'];r=preflight(g,[{**l,'mode':'UV'}],1024);assert not r['errors'];assert r['estimatedRGBABytes']==1024*1024*4;assert preflight(g,[{**l,'meshes':[]}],1024)['errors'];assert preflight(g,[{**l,'enabled':False}],1024)['errors']

def test_highlight_source_unchanged():
    g=fixture();before=raw(g);out=Image.open(io.BytesIO(highlight(g,0,[0])));assert out.width==640 and out.height==480;assert raw(g)==before

def test_revision_persistence_and_dedup(tmp_path):
    g=fixture();data=raw(g);digest=hashlib.sha256(data).hexdigest();w=Workspace(tmp_path);a=w.save(data,digest,'A.glb',[layer('#123456')]);b=w.save(data,digest,'A.glb',[layer('#123456')]);assert a['id']==b['id'];w.save(data,digest,'A.glb',[layer('#789abc')]);assert len(Workspace(tmp_path).list())==2;assert len(list((tmp_path/'sources').glob('*.glb')))==1;p=Workspace(tmp_path).load(a['id']);assert base64.b64decode(p['source'].split(',')[1])==data and p['version']==2
    with pytest.raises(ValueError):w.load('../secret')

def test_revision_retention(tmp_path):
    g=fixture();data=raw(g);d=hashlib.sha256(data).hexdigest();w=Workspace(tmp_path)
    for i in range(23):w.save(data,d,'A.glb',[layer('#%06x'%i)])
    assert len(w.list())==20 and len(list(tmp_path.glob('????????????????????????????????.json')))==20

def test_preferences_roundtrip(tmp_path):
    w=Workspace(tmp_path);assert w.preferences()['mode']=='Simple';p={'mode':'Expert','sidebar':False,'autoPreview':False,'tutorial':True,'shortcuts':{'undo':'Alt+Z'}};w.preferences(p);assert Workspace(tmp_path).preferences()==p
    with pytest.raises(ValueError):w.preferences({'mode':'invalid'})

def test_validate_export_geometry():
    from livery.workspace import validate_export
    g=fixture();out,_,_=bake(g,[layer('#333333')]);assert validate_export(GLB(out),g)['valid'];bad=GLB(out);bad.doc['nodes'][0]['translation']=[1,2,3]
    with pytest.raises(ValueError):validate_export(bad,g)

class IDs(HTMLParser):
    def __init__(self):super().__init__();self.ids=[]
    def handle_starttag(self,tag,attrs):self.ids.extend(v for k,v in attrs if k=='id')

def test_workspace_frontend_contract():
    import re
    h=(ROOT/'web/index.html').read_text();p=IDs();p.feed(h);assert len(set(p.ids))==len(p.ids)
    for id in ['workspaceMode','importWizard','wizardHighlight','weatherStudio','materialStudio','photoStudio','exportStudio','comparisonCanvas','recentDialog','snapshotDialog','commandDialog','helpDialog','completeDialog','camoDesigner','markDialog','labDialog','maskDialog']:assert id in p.ids
    js=(ROOT/'web/app.js').read_text();literal=set(re.findall(r"\$\('([\w-]+)'\)",js));dynamic={'weatherFade'};assert literal-set(p.ids)-dynamic==set(),literal-set(p.ids)-dynamic
    assert 'data-mode=Simple' in (ROOT/'web/workspace.css').read_text()
    if shutil.which('node'):
        r=subprocess.run(['node','--input-type=module','--check'],input=js,text=True,capture_output=True);assert r.returncode==0,r.stderr

def test_workspace_api(tmp_path,monkeypatch):
    monkeypatch.setenv('REBEL_WORKSPACE_PATH',str(tmp_path));s=Server();threading.Thread(target=s.serve_forever,daemon=True).start()
    def call(path,body=None,typ='application/json'):
        data=body if isinstance(body,bytes) else json.dumps(body).encode() if body is not None else None
        req=urllib.request.Request(s.url+path,data=data,headers={'Content-Type':typ});return json.loads(urllib.request.urlopen(req,timeout=30).read())
    try:
        data=raw(fixture());a=call('api/import',data,'application/octet-stream');d=a['sha256'];assert call('api/workspace/analyze',{'sha256':d})['surfaces'];l=layer('#567890');assert not call('api/workspace/preflight',{'sha256':d,'layers':[l],'resolution':1024})['errors'];r=call('api/workspace/save',{'sha256':d,'name':'test.glb','layers':[l]});assert call('api/workspace/revision/'+r['id'])['sha256']==d;assert len(call('api/workspace/revisions'))==1
        r=call('api/bake',{'sha256':d,'layers':[l]});assert call('api/workspace/validate',{'sha256':d,'glb':r['glb']})['valid'];assert call('api/workspace/weather-preview',{'settings':l['settings'],'wear':{'chips':10},'size':96})['png'];assert call('api/workspace/highlight',{'sha256':d,'material':0,'meshes':[0]})['png']
        with urllib.request.urlopen(s.url+'workspace.css') as r:assert r.headers['Content-Type'].startswith('text/css')
        with pytest.raises(urllib.error.HTTPError):call('api/workspace/preflight',{'sha256':'bad','layers':[l]})
    finally:s.shutdown();s.server_close()
