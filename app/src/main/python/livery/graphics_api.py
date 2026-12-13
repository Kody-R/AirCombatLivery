"""Isolated graphics workbench documents, independent of the legacy paint session."""
import hashlib, threading, json, io
from collections import OrderedDict
from PIL import Image, ImageDraw
from .engine import GLB,encode,png
from .graphics import components,edit_material,diagnostics,blueprint,package,render_blender,card
from .rendering import Preview,sheet,VIEWS
class GraphicsDocuments:
    def __init__(self):self.docs=OrderedDict();self.lock=threading.RLock()
    def put(self,data):
        g=GLB(data);key=hashlib.sha256(data).hexdigest()
        with self.lock:
            if key not in self.docs and (len(self.docs)>=8 or sum(len(x) for x in self.docs.values())+len(data)>512*1024**2):raise ValueError('Close a graphics document first (8 documents / 512 MiB maximum)')
            self.docs[key]=data
        return {'id':key,'info':g.info(),'components':components(g)}
    def get(self,key):
        with self.lock:
            if key not in self.docs:raise ValueError('Graphics document is not open')
            return GLB(self.docs[key])
    def close(self,key):
        with self.lock:self.docs.pop(key,None)
    def action(self,action,r,decode):
        if action=='diagnostics':return diagnostics(),None
        if action=='close':self.close(r['id']);return {'closed':True},None
        if action in ('compare','formation'):
            keys=r['ids'];size=int(r.get('size',640))
            if not 1<=len(keys)<=8 or not 96<=size<=1024:raise ValueError('1–8 models, 96–1024px')
            entries=[]
            for i,k in enumerate(keys):
                g=self.get(k);entries.append((str(r.get('names',{}).get(k,f'Aircraft {i+1}'))[:80],Preview(g).render('three-quarter',size,r.get('forward','+Z'),'transparent'),'Model geometry'))
            if action=='compare':out=sheet(entries,'Fleet comparison')
            else:
                out=Image.new('RGBA',(size*2,size),'#52677b')
                for i,(_,im,_) in enumerate(entries):
                    im.thumbnail((size//2,size//2));x=int(size+(i%2*2-1)*((i+1)//2)*size*.19-im.width/2) if i else size-im.width//2;y=int(size*.12+i*size*.10);out.alpha_composite(im,(x,y))
            return png(out),'image/png'
        g=self.get(r['id']);size=int(r.get('size',640));fwd=r.get('forward','+Z')
        if action=='edit':
            data,mat=edit_material(g,int(r['material']),r['meshes'],r['options'],decode);result=self.put(data);result['material']=mat;return result,None
        if action=='download':return encode(g.doc,g.binary,g.other),'model/gltf-binary'
        if action=='blueprint':return png(blueprint(g,size,fwd)),'image/png'
        if action=='package':return package(g,r),'application/zip'
        if action=='render':
            if r.get('renderer')=='blender':
                safe={k:r[k] for k in ('size','environment','angle') if k in r};return render_blender(encode(g.doc,g.binary,g.other),safe),'image/png'
            if not 96<=size<=2048:raise ValueError('CPU preview width 96–2048; choose Blender for 4K/8K')
            photo=decode(r.get('photo'));return png(Preview(g).render(r.get('view','three-quarter'),size,fwd,r.get('environment','transparent'),photo)),'image/png'
        raise ValueError('Unknown graphics action')
