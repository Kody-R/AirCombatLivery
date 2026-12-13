"""Conservative, local visual-livery assistance. No source geometry edits."""
import copy, hashlib, json, re, random, time, threading
from pathlib import Path
import numpy as np
from .advanced import Scene, accessor, orient, bake
from .engine import GLB, DEFAULT, PALETTES, settings, png, encode
from .workspace import analyze, preflight, validate_export
from .fleet import place_anchor, atomic
from .rendering import Preview, sheet

AXES=('+X','-X','+Z','-Z')
PROTECT=re.compile(r'\b(radome|nose cone|canopy|cockpit|glass|hud|exhaust|nozzle|engine|gear|wheel|tire|light|intake)\b',re.I)
# Artistic palettes, not operational camouflage recommendations.
LOOKS=[('Flight Test Gray','Solid','Carrier Gray'),('Desert Heritage','Choco chip','Choco Chip'),('Arctic Aggressor','Splinter','Arctic Ghost'),('Ocean Slate','Digital Splinter','Pacific'),('Forest Heritage','Organic','Vietnam SEA'),('Graphite Prototype','Facet','Graphite'),('Ghost Squadron','Quantum Fragment','Phantom'),('Storm Raven','Stormcloud','Storm Front'),('Sand Wraith','Sandstorm','Dust Devil'),('Midnight Falcon','Ghost Stripe','Midnight Blue'),('Glacier Wolf','Shatterwave','Glacier'),('Alpine Viper','Reptilian','Alpine Stone'),('Steel Mosaic','Mosaic','Steelworks'),('Coastal Mist','Carbon Mist','North Atlantic'),('Pine Fragment','Fractured Slate','Pine Forest'),('Silver Vector','Vector','Silver Shadow')]

def designs(seed=42,style='All'):
    rng=random.Random(int(seed));out=[]
    for name,pat,pal in LOOKS:
        if style!='All' and style.lower() not in (name+' '+pal+' '+pat).lower():continue
        out.append({'name':name,'palette':pal,'settings':settings({**DEFAULT,'pattern':pat,'colors':PALETTES[pal],'seed':rng.randrange(2**32),'rotation':rng.randrange(360),'scale':rng.randrange(45,81),'finish':'Military Matte','detail':75,'resolution':1024})})
    return out

def key(r):return (int(r['material']),int(r['mesh']))

def inspect(g,forward=None):
    base=analyze(g);scene=Scene(g);axis=forward or base['forward']
    if axis not in AXES:raise ValueError('Choose a horizontal forward axis')
    # Use covariance of selected airframe points as an additional axis confidence measure.
    rows=base['surfaces'];pts=[]
    for r in rows:
        mi=r['mesh'];mat=r['material'];m=g.doc['materials'][mat];names=' '.join([r['name'],g.doc['meshes'][mi].get('name','')]);names=re.sub(r'[_-]',' ',names); names=re.sub(r'([a-z])([A-Z])',r'\1 \2',names)
        if PROTECT.search(names) or (r['category']=='Unclassified' and PROTECT.search(re.sub(r'[_-]',' ',m.get('name','')))):
            r.update(protected=True,suggested=False,category='Protected: '+(PROTECT.search(names).group(0) if PROTECT.search(names) else 'material name'))
        if not r['protected'] and r['category']=='Unclassified':
            for kind,words in [('Wing',r'\b(wing|aileron|flap)\b'),('Tail',r'\b(tail|rudder|stabilizer)\b'),('Airframe',r'\b(airframe|fuselage|body|hull)\b')]:
                if re.search(words,names,re.I):r['category']=kind;break
        if r['protected']:r['suggested']=False
        part=[(p,pos,ids) for i,p,pos,ids in scene.parts if i==mi and p.get('material')==mat]
        if not part:r.update(eligible=False,suggested=False)
        r['triangles']=sum(len(ids) for _,_,ids in part);r['area']=float(sum(np.linalg.norm(np.cross(pos[ids[:,1]]-pos[ids[:,0]],pos[ids[:,2]]-pos[ids[:,0]]),axis=1).sum()/2 for _,pos,ids in part))
        r['zones']=[]
        if part:
            q=orient(scene.normalized(np.concatenate([pos for _,pos,_ in part])),{'forward':axis});r['bounds']=[q.min(0).tolist(),q.max(0).tolist()];r['zones']=[name for name,cond in [('Upper',q[:,1]>=0),('Lower',q[:,1]<0)] if cond.any()]
            if r['category']=='Wing':r['zones'].append('Wing')
            if r['category']=='Tail':r['zones'].append('Tail')
        r['confidence']='named component' if r['category']!='Unclassified' else 'manual confirmation required'
        if r['suggested']:pts.extend(pos for _,pos,_ in part)
    if pts:
        p=np.concatenate(pts);span=np.ptp(p,axis=0);ratio=max(span[0],span[2])/max(min(span[0],span[2]),1e-9)
        if forward is None and ratio>1.15:
            suggested='+X' if span[0]>span[2] else '+Z'
            if suggested!=axis:return inspect(g,suggested)
    else:ratio=1.
    missing=[];d=g.doc
    for i,m in enumerate(d.get('materials',[])):
        for label,t in [('base color',m.get('pbrMetallicRoughness',{}).get('baseColorTexture')),('metallic roughness',m.get('pbrMetallicRoughness',{}).get('metallicRoughnessTexture')),('normal',m.get('normalTexture')),('occlusion',m.get('occlusionTexture')),('emissive',m.get('emissiveTexture'))]:
            if t is None:continue
            try:
                src=d['textures'][t['index']]['source'];g.image(src)
            except (KeyError,IndexError,ValueError,OSError,TypeError) as e:missing.append({'material':i,'map':label,'error':str(e)})
    targets=[r for r in rows if r['suggested']];area=sum(r['area'] for r in rows);coverage=sum(r['area'] for r in targets)/area if area else 0
    tex_sizes=[max(m['size']) for m in g.info()['materials'] if m['size'] and m['index'] in {r['material'] for r in targets}];triangles=sum(r['triangles'] for r in targets);quality=4096 if max(tex_sizes or [0])>=4096 else 2048 if triangles>=20000 or max(tex_sizes or [0])>=1024 else 1024
    return {**base,'resolution':quality,'forward':axis,'orientationNote':'Axis estimated from airframe bounds; nose direction and Y-up must be confirmed.','axisRatio':float(ratio),'surfaces':rows,'missingTextures':missing,'grade':'C' if not targets or missing else 'B' if any(r['eligible'] and not r['protected'] and not r['suggested'] for r in rows) else 'A','areaCoverage':coverage,'scale':int(np.clip(45+15*ratio,45,80)),'recommendations':[x['name'] for x in designs() if x['settings']['pattern'] in (('Solid','Organic','Stormcloud') if ratio<1.2 else ('Solid','Splinter','Facet','Quantum Fragment'))],'warnings':['Protection applies to separable mesh/material pairs only. Combined radomes or exhausts require manual masks.','Grade is preliminary until UV diagnostics are run.']}

def select(report,chosen):
    if not isinstance(chosen,list):raise ValueError('Select surface pairs')
    allowed={key(r):r for r in report['surfaces']};out={}
    for pair in chosen:
        k=tuple(pair)
        if k not in allowed or not allowed[k]['eligible'] or allowed[k]['protected']:raise ValueError('Invalid or protected paint target')
        out.setdefault(k[0],set()).add(k[1])
    if not out:raise ValueError('Select at least one eligible surface')
    return {m:sorted(ids) for m,ids in sorted(out.items())}

def diagnostics(g,report,chosen):
    start=time.perf_counter();scene=Scene(g);groups=select(report,chosen);results=[]
    for mat,meshes in groups.items():
        try:
            _,_,r=scene.raster(mat,meshes,(256,256),padding=0);r['overlapPercent']=100*r['overlap_texels']/max(1,r['covered_texels']);r['atlasFillPercent']=100*r['covered_texels']/65536
        except ValueError as e:r={'error':str(e)}
        results.append({'material':mat,'meshes':meshes,**r})
    area=sum(r['area'] for r in report['surfaces']);selected=sum(r['area'] for r in report['surfaces'] if r['mesh'] in groups.get(r['material'],[]))
    grade='C' if any(r.get('error') for r in results) or report['missingTextures'] else 'B' if any(r.get('overlapPercent',0)>1 for r in results) else 'A'
    return {'groups':results,'grade':grade,'resolution':256,'selectedAreaPercent':100*selected/max(area,1e-12),'seconds':time.perf_counter()-start,'note':'Sampled UV diagnostics; not a full unwrap or guaranteed final-resolution coverage.'}

def highlight(g,groups,forward):
    d=copy.deepcopy(g.doc);m=d.setdefault('materials',[]);i=len(m)
    for c in ([.08,.70,.35,1],[.23,.26,.30,1]):m.append({'pbrMetallicRoughness':{'baseColorFactor':c,'roughnessFactor':1,'metallicFactor':0},'doubleSided':True})
    for mi,mesh in enumerate(d['meshes']):
        for p in mesh['primitives']:p['material']=i+(0 if mi in groups.get(p.get('material'),[]) else 1)
    return png(Preview(GLB(encode(d,g.binary,g.other))).render(size=480,forward=forward,environment='studio'))

def plan(g,report,req):
    groups=select(report,req['chosen']);forward=report['forward'];s=settings(req['settings']);s['resolution']=int(req.get('resolution',report['resolution']));s=settings(s)
    if s['resolution']>4096 or s['resolution']==0:raise ValueError('Assisted painting supports 512–4096px')
    mode=req.get('projection','UV');zone=req.get('zone','All');layers=[];warnings=[];marks=[]
    for mat,meshes in groups.items():
        common={'material':mat,'meshes':meshes,'forward':forward,'enabled':True,'mode':mode,'zone':'All','settings':copy.deepcopy(s),'strokes':[]}
        if zone in ('Wing','Tail'):
            ids=[r['mesh'] for r in report['surfaces'] if r['material']==mat and r['mesh'] in meshes and zone in r['zones']]
            if not ids:continue
            common['meshes']=ids
        elif zone=='Upper/lower':
            layers.append({**copy.deepcopy(common),'name':'Upper camouflage','zone':'Upper'});layers.append({**copy.deepcopy(common),'name':'Lower paint','zone':'Lower','settings':settings({**s,'pattern':'Solid','colors':[req.get('lower','#9ca3a8')]})});continue
        elif zone not in ('All','Upper','Lower'):raise ValueError('Unknown zone')
        else:common['zone']=zone
        layers.append({**common,'name':str(req.get('name','Assisted camouflage'))[:100]})
    if not layers:raise ValueError('No separately classified surfaces for this zone')
    if req.get('markings'):
        scene=Scene(g);specs=[('upper-left-wing','Compass shield','',.12,True),('nose-left','Compass shield','',.095,True),('tail-left','Tail code',str(req.get('tail','RF'))[:12],.14,True),('rear-left','Serial number',str(req.get('serial','26-0001'))[:20],.22,True)]
        for anchor,kind,text,width,mirror in specs:
            hit=None
            for mat,meshes in groups.items():
                try:hit=place_anchor(scene,mat,meshes,forward,anchor);break
                except ValueError:continue
            if hit is None:warnings.append('No surface found: '+anchor);continue
            # Size relative to actual aircraft bounds; user may edit placement later.
            decal={'art':{'kind':kind,'text':text,'fg':'#d0d4d4','bg':'#535d65','low':True},'width':float(np.clip(width*max(.6,min(1.2,scene.span[2 if forward.endswith('X') else 0]/scene.unit/.65)),.05,.3)),'depth':.04,'opacity':85,'mirror':mirror,'rotation':0,**hit}
            layers.append({'name':anchor,'material':mat,'meshes':meshes,'forward':forward,'settings':settings({**s,'finish':'Original'}),'mode':'UV','zone':'All','enabled':True,'strokes':[],'decal':decal});marks.append({'anchor':anchor,'material':mat,'meshes':meshes,**hit,'width':decal['width']})
    check=preflight(g,layers)
    if check['errors']:raise ValueError('; '.join(check['errors']))
    return {'layers':layers,'warnings':warnings+check['warnings']+['Inspect the preview and UV report before final export; shared UVs may duplicate markings or mix zones.'],'placements':marks,'preflight':check}

def preview(g,layers,forward):
    start=time.perf_counter();ls=copy.deepcopy(layers)
    for l in ls:l['settings']['resolution']=512
    out,_,reports=bake(g,ls);check=validate_export(GLB(out),g);im=Preview(GLB(out)).render(size=480,forward=forward,environment='studio')
    return {'png':png(im),'reports':reports,'validation':check,'seconds':time.perf_counter()-start,'resolution':512,'coverageWarnings':['Marking has very low texture coverage: '+str(d.get('kind')) for r in reports for d in r.get('decals',[]) if d['painted_texels']<16]}

class Profiles:
    def __init__(self,root):self.root=Path(root);self.lock=threading.RLock()
    def list(self):
        with self.lock:
            p=self.root/'assist_profiles.json';return json.loads(p.read_text('utf-8')) if p.exists() else []
    def save(self,digest,name,request):
        if not re.fullmatch('[0-9a-f]{64}',digest):raise ValueError('Invalid model checksum')
        with self.lock:
            records=self.list();r={'id':hashlib.sha256(json.dumps([digest,name,request],sort_keys=True).encode()).hexdigest(),'sha256':digest,'name':str(name)[:100],'request':copy.deepcopy(request)};records=[x for x in records if x['id']!=r['id']];records.insert(0,r);self.root.mkdir(parents=True,exist_ok=True);atomic(self.root/'assist_profiles.json',json.dumps(records[:100]).encode());return r
