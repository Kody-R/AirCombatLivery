"""Mobile effects library and protected layer construction."""
import copy,json
from livery.effects import PRESETS,normalize,sample
from livery.engine import settings,png
from livery.assist import select
from livery.fleet import atomic
from livery.preview_cache import PreviewCache

class EffectsLibrary:
    def __init__(self,root):self.path=root/'effects-library.json';self.cache=PreviewCache(root/'effect-cache',16*1024**2)
    def read(self):
        try:return json.loads(self.path.read_text())
        except (OSError,ValueError):return {'favorites':[],'custom':[],'recent':[]}
    def change(self,q):
        d=self.read();action=q['action']
        if action=='favorite':
            name=q['name']
            if name not in PRESETS:raise ValueError('Unknown effect')
            if name in d['favorites']:d['favorites'].remove(name)
            else:d['favorites'].append(name)
        elif action in ('save','recent'):
            value=normalize(q['effect']);name=str(q.get('name',value['preset'])).strip()[:80]
            if not name:raise ValueError('Name the effect')
            kind='custom' if action=='save' else 'recent';d[kind]=([{'name':name,'effect':value}]+[x for x in d[kind] if (x['name']!=name if action=='save' else x['effect']!=value)])[:32 if action=='save' else 12]
        elif action=='delete':d['custom']=[x for x in d['custom'] if x['name']!=q['name']]
        else:raise ValueError('Invalid library action')
        data=json.dumps(d,allow_nan=False).encode()
        if len(data)>12*1024**2:raise ValueError('Effects library exceeds 12 MiB; delete unused presets')
        atomic(self.path,data);return d
    def preview(self,q):
        effect=normalize(q['effect']);size=int(q.get('size',128));shape=q.get('shape','panel');return self.cache.get({'effects':2,'effect':effect,'size':size,'shape':shape},lambda:png(sample(effect,size,shape)))

def validate_layers(g,report,layers):
    total=0
    for l in layers:
        if 'specialEffect' not in l:continue
        effect=normalize(l['specialEffect']);total+=sum(len(v) for v in effect.get('workshop',{}).get('maps',{}).values())
        if total>8*1024**2:raise ValueError('Project workshop maps exceed 8 MiB')
        select(report,[[l['material'],m] for m in l['meshes']])
        if l.get('mode','UV')!='UV' or l.get('zone','All')!='All' or any(l.get(k) for k in ('decal','wearOnly','materialEdit','mask','imported','adjustment')):raise ValueError('Special effects use independent UV-space layers')
        if 'KHR_materials_unlit' in g.doc['materials'][l['material']].get('extensions',{}):raise ValueError('Effects require a lit material')

def layers_for(g,report,q,resolution):
    effect=normalize(q['effect']);groups=select(report,q['chosen']);s=settings({'pattern':'Solid','colors':effect['colors'],'finish':'Original','detail':0,'protect_dark':False,'opacity':q.get('opacity',100),'resolution':resolution});out=[]
    for mat,meshes in groups.items():out.append({'name':str(q.get('name',effect.get('automotive',{}).get('preset',effect['preset'])))[:100],'material':mat,'meshes':meshes,'enabled':True,'mode':'UV','zone':'All','settings':s,'strokes':[],'specialEffect':copy.deepcopy(effect)})
    validate_layers(g,report,out);return out
