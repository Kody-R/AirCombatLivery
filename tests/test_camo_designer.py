import base64,io,json,shutil,subprocess,threading,urllib.request
from pathlib import Path
from html.parser import HTMLParser
import pytest
from PIL import Image
from livery.server import Server
from livery.engine import generate

ROOT=Path(__file__).resolve().parents[1]
class IDs(HTMLParser):
    def __init__(self):super().__init__();self.ids=[]
    def handle_starttag(self,tag,attrs):self.ids.extend(v for k,v in attrs if k=='id')

def test_controls_relocated_without_duplicates():
    h=(ROOT/'web/index.html').read_text();p=IDs();p.feed(h);assert len(p.ids)==len(set(p.ids))
    right=h.split('<aside class="right">',1)[1].split('</aside>',1)[0];dialog=h.split('<dialog id="camoDesigner"',1)[1].split('</dialog>',1)[0]
    for name in ['pattern','palette','ranges','hybridControls','seed','weights','finish','patternFile']:
        assert f'id="{name}"' not in right and f'id="{name}"' in dialog
    for name in ['openCamoDesigner','apply','mode','zone','resolution','editMask']:assert f'id="{name}"' in right

def test_sample_renderer_node():
    if not shutil.which('node'):pytest.skip('Optional Node.js for renderer numerical tests')
    result=subprocess.run(['node',str(ROOT/'tests/camo_sample_test.mjs')],capture_output=True,text=True,timeout=30);assert result.returncode==0,result.stderr

def test_designer_static_and_preview_api():
    s=Server();threading.Thread(target=s.serve_forever,daemon=True).start()
    try:
        for path,content in [('camo-designer.css','text/css'),('camo-sample.js','javascript')]:
            with urllib.request.urlopen(s.url+path) as r:assert content in r.headers['Content-Type'] and len(r.read())>100
        settings={'pattern':'Digital Splinter','secondary':'Hexagonal','blend':'Nested','seed':42,'colors':['#43596e','#8494a3','#b2bac0','#26313e']}
        q=urllib.request.Request(s.url+'api/pattern',data=json.dumps({'settings':settings,'size':384}).encode(),headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(q) as r:res=json.load(r)
        actual=Image.open(io.BytesIO(base64.b64decode(res['png'])));expected=generate((384,384),settings);assert actual.tobytes()==expected.tobytes();assert s.model is None
    finally:s.shutdown();s.server_close()
