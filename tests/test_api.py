import json,threading,urllib.request,urllib.error,base64
from livery.server import Server
from livery.engine import GLB,encode,png
from PIL import Image

def test_api():
    s=Server();threading.Thread(target=s.serve_forever,daemon=True).start()
    try:
        def call(path,body=None,typ=None):
            req=urllib.request.Request(s.url.rstrip('/')+path,data=body,headers={'Content-Type':typ} if typ else {})
            with urllib.request.urlopen(req,timeout=15) as r:return json.loads(r.read())
        config=call('/api/config');assert len(config['patterns'])==68
        data=png(Image.new('RGB',(16,16),'gray'));doc={'asset':{'version':'2.0'},'buffers':[{'byteLength':len(data)}],'bufferViews':[{'buffer':0,'byteLength':len(data)}],'images':[{'bufferView':0,'mimeType':'image/png'}],'textures':[{'source':0}],'materials':[{'pbrMetallicRoughness':{'baseColorTexture':{'index':0}}}],'meshes':[{'primitives':[{'material':0,'attributes':{'TEXCOORD_0':0}}]}]};info=call('/api/import',encode(doc,data),'application/octet-stream');assert info['meshCount']==1
        req={'sha256':info['sha256'],'material':0,'meshes':[0],'settings':{'pattern':'Solid','colors':['#abcdef']}}
        output=call('/api/paint',json.dumps(req).encode(),'application/json');assert len(GLB(base64.b64decode(output['glb'])).doc['images'])==2
        req['sha256']='wrong';
        try:call('/api/paint',json.dumps(req).encode(),'application/json')
        except urllib.error.HTTPError as e:assert e.code==400
        else:raise AssertionError('Wrong source digest accepted')
    finally:s.shutdown();s.server_close()
