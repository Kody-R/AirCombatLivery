"""Offline bounded paint formula library with portable packages."""
import json,uuid
from livery.automotive import PRESETS,normalize,sample
from livery.engine import png
from livery.fleet import atomic
from livery.preview_cache import PreviewCache

class PaintLibrary:
    def __init__(self,root):self.path=root/'automotive.json';self.cache=PreviewCache(root/'automotive-cache',16*1024**2)
    def read(self):
        try:return json.loads(self.path.read_text())
        except (OSError,ValueError):return {'favorites':[],'formulas':[]}
    def preview(self,q):
        f=normalize(q['formula']);size=int(q.get('size',128));angle=float(q.get('angle',25));return self.cache.get({'v':1,'formula':f,'size':size,'angle':angle},lambda:png(sample(f,size,angle)))
    def change(self,q):
        d=self.read();action=q.get('action')
        def row(name,f):
            name=str(name).strip()[:80]
            if not name:raise ValueError('Name the paint formula')
            return {'id':uuid.uuid4().hex,'name':name,'formula':normalize(f)}
        if action=='favorite':
            name=q['name']
            if name not in PRESETS:raise ValueError('Unknown automotive preset')
            if name in d['favorites']:d['favorites'].remove(name)
            else:d['favorites'].append(name)
        elif action=='save':
            r=row(q['name'],q['formula']);d['formulas']=[r]+[x for x in d['formulas'] if x['name']!=r['name']]
        elif action=='delete':d['formulas']=[x for x in d['formulas'] if x['id']!=q['id']]
        elif action=='import':
            doc=q['document']
            if not isinstance(doc,dict) or doc.get('format')!='rebel-automotive' or doc.get('version')!=1 or not isinstance(doc.get('formulas'),list) or len(doc['formulas'])>64:raise ValueError('Invalid paint package')
            items=[row(x['name'],x['formula']) for x in doc['formulas']];names={x['name'] for x in items};d['formulas']=items+[x for x in d['formulas'] if x['name'] not in names]
        else:raise ValueError('Unknown paint library action')
        if len(d['formulas'])>64:raise ValueError('Maximum 64 saved formulas')
        atomic(self.path,json.dumps(d,allow_nan=False).encode());return d
    def package(self):return {'format':'rebel-automotive','version':1,'formulas':self.read()['formulas']}
