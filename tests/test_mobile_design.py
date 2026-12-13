import copy, hashlib, json, re, urllib.error
from pathlib import Path
import pytest
from test_mobile import server
from test_assist import named
from livery.engine import encode, GLB
from livery.workspace import validate_export
from mobile_server import MobileServer
from mobile_design import DEFAULT_PREFS, DesignLibrary, edit_layers

def setup(c):
    g=named();raw=encode(g.doc,g.binary,g.other);r=c.req('/api/import',raw,True)
    q={'sha256':r['sha256'],'chosen':[[0,0],[1,2]],'settings':{'pattern':'Solid','colors':['#557799']},'projection':'UV','zone':'All'}
    return raw,q

def test_library_and_preferences(server):
    s,c=server
    r=c.req('/api/library',{'action':'favorite','kind':'patterns','name':'Solid'});assert r['patterns']==['Solid']
    r=c.req('/api/library',{'action':'save','name':'Arctic','settings':{'pattern':'Solid','colors':['#abcdef']}});assert r['presets'][0]['settings']['colors']==['#abcdef']
    r=c.req('/api/library',{'action':'recent','settings':{'pattern':'Solid'}});assert len(r['recent'])==1
    prefs={**DEFAULT_PREFS,'fps':15,'battery':True,'toolbar':['importBtn','layersBtn','exportBtn']}
    r=c.req('/api/library',{'action':'preferences','value':prefs});assert r['preferences']==prefs
    assert DesignLibrary(s.root).read()==r
    with pytest.raises(urllib.error.HTTPError):c.req('/api/library',{'action':'preferences','value':{**prefs,'fps':500}})

def test_layer_history_and_recovery(server):
    s,c=server;raw,q=setup(c);r=c.req('/api/apply',q);original=copy.deepcopy(r['layers']);sha=q['sha256']
    r=c.req('/api/apply',{**q,'append':True,'chosen':[[0,0]],'settings':{'pattern':'Solid','colors':['#aa8844']}});assert len(r['layers'])==3
    def edit(action,index,**extra):return c.req('/api/layers',{'sha256':sha,'action':action,'index':index,**extra})
    r=edit('duplicate',0);assert len(r['layers'])==4
    r=edit('opacity',1,value=37);assert r['layers'][1]['settings']['opacity']==37
    r=edit('move',1,to=3);assert r['layers'][3]['settings']['opacity']==37
    r=edit('visibility',3,value=False);assert not r['layers'][3]['enabled']
    r=edit('delete',3);assert len(r['layers'])==3
    r=c.req('/api/history',{'sha256':sha,'action':'undo'});assert len(r['layers'])==4 and not r['layers'][3]['enabled']
    r=c.req('/api/history',{'sha256':sha,'action':'redo'});assert len(r['layers'])==3
    s2=MobileServer(s.root,s.web,4096,2000)
    try:s2.recover();assert s2.layers==r['layers'];assert s2.raw==raw
    finally:s2.server_close()
    assert c.req('/api/source')==raw

def test_draft_not_exportable_or_committed(server):
    s,c=server;raw,q=setup(c);r=c.req('/api/apply',q);rev=r['revision'];draft=c.req('/api/draft-bake',{**q,'settings':{'pattern':'Solid','colors':['#ff0000']}})
    assert c.done(draft['id'])['state']=='done';assert c.done(draft['id'])['draft']
    result=c.req('/api/download/preview/'+draft['id']);assert validate_export(GLB(result),GLB(raw))['valid']
    with pytest.raises(urllib.error.HTTPError):c.req('/api/download/job/'+draft['id'])
    assert c.req('/api/state')['revision']==rev
    assert c.req('/api/state')['layers']==r['layers'];assert c.req('/api/source')==raw
    final=c.req('/api/bake',{'sha256':q['sha256']});assert c.done(final['id'])['state']=='done';assert c.req('/api/download/job/'+final['id'])!=result

def test_delete_last_layer_recovery(server):
    s,c=server;raw,q=setup(c);c.req('/api/apply',{**q,'chosen':[[0,0]]});r=c.req('/api/layers',{'sha256':q['sha256'],'action':'delete','index':0});assert not r['layers'];assert r['canUndo'];s2=MobileServer(s.root,s.web,4096,2000)
    try:s2.recover();assert s2.raw==raw and not s2.layers
    finally:s2.server_close()
    assert len(c.req('/api/history',{'sha256':q['sha256'],'action':'undo'})['layers'])==1

def test_hidden_layer_project_recovery(server):
    s,c=server;raw,q=setup(c);c.req('/api/apply',{**q,'chosen':[[0,0]]});r=c.req('/api/layers',{'sha256':q['sha256'],'action':'visibility','index':0,'value':False});s2=MobileServer(s.root,s.web,4096,2000)
    try:s2.recover();assert s2.layers==r['layers'];assert s2.recovery_error is None
    finally:s2.server_close()
    with pytest.raises(urllib.error.HTTPError):c.req('/api/bake',{'sha256':q['sha256']})

def test_mobile_html_ids():
    web=Path(__file__).resolve().parents[1]/'app/src/main/assets/web';html=(web/'index.html').read_text();js=(web/'mobile.js').read_text();ids=re.findall(r'id="([^"]+)"',html);assert len(ids)==len(set(ids));assert set(re.findall(r"\$\('([^']+)'\)",js))<=set(ids)

def test_highlight_and_cache(server):
    s,c=server;raw,q=setup(c);assert c.req('/api/highlight',q).startswith(b'\x89PNG');p={'settings':{'pattern':'Solid'},'size':128};assert c.req('/api/pattern',p)==c.req('/api/pattern',p);assert c.req('/api/performance')['previewCacheHits']>=1

def test_draft_cache_reuse(server):
    s,c=server;raw,q=setup(c);j=c.req('/api/draft-bake',q);assert c.done(j['id'])['state']=='done'
    first=c.req('/api/download/preview/'+j['id']);assert c.req('/api/performance')['draftCacheBytes']>=len(first)
    j2=c.req('/api/draft-bake',q);assert c.done(j2['id'])['state']=='done';assert c.req('/api/performance')['draftCacheHits']==1
    assert c.req('/api/download/preview/'+j2['id'])==first
