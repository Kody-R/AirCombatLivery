"""Local collector preset gallery, portable bounded JSON interchange."""
import json,uuid
from livery.effects import normalize
from livery.fleet import atomic
from livery.workshop import RARITIES

LIMIT=8*1024**2
class Collections:
    def __init__(self,root):self.path=root/'skin-collections.json'
    def read(self):
        try:return json.loads(self.path.read_text())
        except FileNotFoundError:return []
    @staticmethod
    def entry(q):
        effect=normalize(q['effect']);w=effect.get('workshop',{});name=str(q.get('name','')).strip()[:80];collection=str(q.get('collection',w.get('collection',''))).strip()[:80];rarity=q.get('rarity',w.get('rarity','Common'))
        if not name or not collection or rarity not in RARITIES:raise ValueError('Name your skin and collection; choose a rarity')
        from livery.workshop import normalize_workshop
        effect['workshop']=normalize_workshop({**w,'collection':collection,'rarity':rarity})
        return {'id':uuid.uuid4().hex,'name':name,'collection':collection,'rarity':rarity,'effect':effect}
    def change(self,q):
        rows=self.read();action=q['action']
        if action=='save':new=[self.entry(q)]
        elif action=='import':
            doc=q['document']
            if not isinstance(doc,dict) or doc.get('format')!='rebel-skin-collection' or doc.get('version')!=1 or not isinstance(doc.get('skins'),list) or len(doc['skins'])>64:raise ValueError('Invalid skin collection file')
            new=[self.entry(x) for x in doc['skins']]
        elif action=='delete':new=[];rows=[x for x in rows if x['id']!=q['id']]
        else:raise ValueError('Invalid collection action')
        for item in new:rows=[x for x in rows if (x['name'],x['collection'])!=(item['name'],item['collection'])]+[item]
        data=json.dumps(rows,allow_nan=False).encode()
        if len(rows)>64 or len(data)>LIMIT:raise ValueError('Collection limit: 64 skins or 8 MiB total')
        atomic(self.path,data);return rows
    def export(self,id):
        rows=self.read();selected=next((x for x in rows if x['id']==id),None)
        if selected is None:raise ValueError('Collection not found')
        return {'format':'rebel-skin-collection','version':1,'skins':[x for x in rows if x['collection']==selected['collection']]}
