"""Versioned mobile appearance library and bounded, non-destructive layer edits."""
import copy, json, uuid
from livery.engine import settings, PATTERNS, PALETTES
from livery.fleet import atomic

DEFAULT_PREFS={'fps':30,'scale':1.0,'battery':False,'lowMemory':False,'toolbar':['importBtn','camoBtn','surfaceBtn','projectsBtn','exportBtn'],'panelExpanded':True,'environment':'Studio','environmentStrength':.8,'environmentRotation':0,'exposure':1.,'bloom':False,'bloomStrength':.45,'bloomThreshold':1.,'animateEffects':False,'animationMode':'Pulse','animationSpeed':1.,'animationDirection':0.,'animationIntensity':.7}
TOOLS=['importBtn','camoBtn','surfaceBtn','projectsBtn','exportBtn','layersBtn','compareQuick','markingsBtn','weatherBtn','photoBtn','materialBtn','effectsBtn','autoBtn']

def preferences(q):
    p={**DEFAULT_PREFS,**q};out={k:p[k] for k in DEFAULT_PREFS}
    if p['fps'] not in (15,30,60) or p['scale'] not in (.5,.75,1,1.5):raise ValueError('Invalid rendering preferences')
    if any(type(p[k]) is not bool for k in ('battery','lowMemory','panelExpanded','bloom','animateEffects')):raise ValueError('Invalid toggle')
    if p['environment'] not in ('Studio','Daylight','Overcast','Hangar','Dusk','Inspection','Dark showroom','Automotive showroom','Classic garage'):raise ValueError('Invalid environment')
    for k,lo,hi in [('environmentStrength',0,1),('environmentRotation',-180,180),('exposure',.25,2),('bloomStrength',0,1),('bloomThreshold',.25,4)]:
        if type(p[k]) not in (int,float) or not lo<=p[k]<=hi:raise ValueError('Invalid '+k)
    if p['animationMode'] not in ('Pulse','Plasma','Circuit','Spectrum','Lava'):raise ValueError('Invalid animation mode')
    for k,lo,hi in [('animationSpeed',.1,3),('animationDirection',-180,180),('animationIntensity',0,1)]:
        if type(p[k]) not in (int,float) or not lo<=p[k]<=hi:raise ValueError('Invalid '+k)
    t=p['toolbar']
    if not isinstance(t,list) or not 3<=len(t)<=12 or len(set(t))!=len(t) or any(x not in TOOLS for x in t):raise ValueError('Choose 3–12 unique toolbar tools')
    return out

def appearance(q):
    # Only canonical settings, not arbitrary nested client data.
    from livery.engine import DEFAULT
    from livery.lab import LAB_DEFAULT
    return settings({k:v for k,v in q.items() if k in DEFAULT or k in LAB_DEFAULT})

class DesignLibrary:
    def __init__(self,root):self.path=root/'mobile-design.json'
    def read(self):
        try:
            d=json.loads(self.path.read_text());d['preferences']=preferences(d.get('preferences',{}));return d
        except (OSError,ValueError):return {'presets':[],'recent':[],'patterns':[],'palettes':[],'preferences':copy.deepcopy(DEFAULT_PREFS)}
    def change(self,q):
        d=self.read();action=q['action']
        if action=='preferences':d['preferences']=preferences(q['value'])
        elif action=='favorite':
            kind=q['kind'];name=q['name'];valid={'patterns':PATTERNS,'palettes':PALETTES}
            if kind not in valid or name not in valid[kind]:raise ValueError('Invalid favorite')
            if name in d[kind]:d[kind].remove(name)
            else:d[kind].append(name)
        elif action in ('save','recent'):
            s=appearance(q['settings']);kind='presets' if action=='save' else 'recent';name=str(q.get('name',s['pattern'])).strip()[:80] or s['pattern'];r={'id':uuid.uuid4().hex,'name':name,'settings':s}
            d[kind]=[r]+[x for x in d[kind] if not (x['name']==name if kind=='presets' else x['settings']==s)];d[kind]=d[kind][:50 if kind=='presets' else 12]
        elif action=='delete':d['presets']=[r for r in d['presets'] if r['id']!=q['id']]
        else:raise ValueError('Unknown library action')
        atomic(self.path,json.dumps(d,allow_nan=False).encode());return d

def edit_layers(layers,q):
    out=copy.deepcopy(layers);i=q.get('index');action=q['action']
    if type(i) is not int or not 0<=i<len(out):raise ValueError('Layer no longer exists')
    l=out[i]
    if action=='duplicate':out.insert(i+1,copy.deepcopy(l));out[i+1]['name']=str(l.get('name','Paint'))[:90]+' copy'
    elif action=='delete':out.pop(i)
    elif action=='move':
        to=q['to']
        if type(to) is not int or not 0<=to<len(out):raise ValueError('Invalid destination')
        out.insert(to,out.pop(i))
    elif action=='visibility':l['enabled']=bool(q['value'])
    elif action=='rename':l['name']=str(q['value']).strip()[:100] or 'Paint layer'
    elif action=='decal-transform':
        from mobile_livery import number
        if not l.get('decal'):raise ValueError('Not a decal layer')
        l['decal']['width']=number(q['width'],.005,.5);l['decal']['rotation']=number(q['rotation'],-360,360)
    elif action=='weather-values':
        from mobile_livery import wear_values
        if not l.get('wearOnly'):raise ValueError('Not an independent weather layer')
        l['wear']=wear_values(q['wear'])
    elif action=='effect-values':
        from livery.effects import normalize
        if not l.get('specialEffect'):raise ValueError('Not an effect layer')
        l['specialEffect']=normalize(q['effect'])
    elif action=='opacity':
        v=int(q['value'])
        if not 0<=v<=100:raise ValueError('Opacity outside range')
        if l.get('decal'):l['decal']['opacity']=v
        elif l.get('adjustment') or l.get('materialEdit') is not None:raise ValueError('Adjustment/material opacity is not editable here')
        else:l['settings']={**l['settings'],'opacity':v}
    else:raise ValueError('Unknown layer action')
    if len(out)>32:raise ValueError('Maximum 32 layers')
    return out


class DraftCache:
    """Bounded on-disk cache of 512px drafts, keyed by source, layers and engine version.
    Cached bytes are structurally checked by BakeQueue before being exposed.
    """
    def __init__(self,root,limit=64*1024**2):
        self.root=root;self.limit=limit;self.hits=0;self.misses=0
    def runner(self,sha,base_runner):
        import hashlib, os
        from livery.numeric import BACKEND
        from livery.engine import GLB
        from livery.workspace import validate_export
        def run(model,layers,decoder,progress):
            key=hashlib.sha256(json.dumps(['mobile-0.9.0',BACKEND,sha,layers],sort_keys=True).encode()).hexdigest();path=self.root/(key+'.glb')
            try:
                progress('Checking draft cache',5);data=path.read_bytes();validate_export(GLB(data),model);os.utime(path,None);self.hits+=1;return data,[],[]
            except (OSError,ValueError,KeyError,IndexError,TypeError):self.misses+=1
            data,previews,reports=base_runner(model,layers,decoder,progress=progress)
            progress('Validating draft for cache',88);validate_export(GLB(data),model)
            if len(data)<=self.limit:
                try:
                    self.root.mkdir(parents=True,exist_ok=True);atomic(path,data)
                    entries=sorted(self.root.glob('*.glb'),key=lambda p:p.stat().st_mtime);total=sum(p.stat().st_size for p in entries)
                    for p in entries:
                        if total<=self.limit:break
                        total-=p.stat().st_size;p.unlink(missing_ok=True)
                except OSError:pass
            return data,previews,reports
        return run
