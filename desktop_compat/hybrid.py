"""Hybrid paint formulas: bounded, deterministic composition of existing engines."""
import math
import numpy as np
from PIL import Image

# name, automotive preset, pattern, palette, relief, accent, blend
ROWS=(
 ('Metallic Woodland','Emerald Metallic','Organic','Woodland','None','None',0),
 ('Pearl Splinter','Ice Blue Pearl','Splinter','Arctic','None','None',0),
 ('Candy Carbon','Candy Apple Red','Solid','Stealth','Carbon fiber','None',0),
 ('Holographic Tiger','Rainbow Chrome','Tiger stripe','Aggressor','None','Prism Shift',.28),
 ('Gilded Engraving','Liquid Gold','Solid','Stealth','Raised engraving','None',0),
 ('Silver Damascus','Liquid Silver','Solid','Low visibility','Layered Damascus','None',0),
 ('Neon Digital','Electric Blue','Digital','Stealth','None','Neon Circuit',.32),
 ('Frozen Forged','Frozen Blue','Splinter','Arctic','Forged carbon','Frozen Pulse',.18),
 ('Prismatic Honeycomb','Cosmic Prism','Honeycomb Armor','Oceanic','Crystalline','None',0),
 ('Molten Copper','Copper Metallic','Organic','Desert','Hammered metal','Molten Core',.45),
 ('Satin Night Tiger','Satin Graphite','Tiger stripe','Stealth','Brushed titanium','None',0),
 ('Candy Desert','Candy Tangerine','Choco chip','Desert','None','None',0),
 ('Pearl Ocean','Ocean Pearl','Digital','Oceanic','None','None',0),
 ('Royal Obsidian','Black Chrome','Solid','Stealth','Recessed engraving','Engraved Royal Gold',.3),
 ('Electric Prism','Diamond Prism','Geometric','Aggressor','Metal flake','Voltage Surge',.25),
 ('Matte Arctic','Matte White','Splinter','Arctic','None','None',0),
)

def normalize(q):
    from .engine import PATTERNS,PALETTES,settings
    from .effects import PRESETS,rgb
    from .workshop import RELIEFS
    if not isinstance(q,dict):raise ValueError('Invalid hybrid formula')
    pattern=q.get('pattern','Solid');palette=q.get('palette','Woodland');relief=q.get('relief','None');effect=q.get('effect','None')
    if pattern not in PATTERNS or palette not in PALETTES or relief not in RELIEFS or effect not in ('None',*PRESETS):raise ValueError('Unknown hybrid component')
    colors=q.get('colors') or PALETTES[palette];s=settings({'pattern':pattern,'colors':colors,'scale':q.get('scale',50),'rotation':q.get('rotation',0),'seed':q.get('seed',42),'detail':0})
    out={k:s[k] for k in ('pattern','colors','scale','rotation','seed')};out.update(palette=palette,relief=relief,effect=effect,glowColor=q.get('glowColor','#FFFFFF'),tintGlow=bool(q.get('tintGlow',False)))
    rgb(out['glowColor'])
    for k,d,hi in [('patternBlend',1,1),('effectBlend',.3,1),('depth',.65,1),('surfaceBlend',.5,1),('frequency',1,3),('emission',1,4)]:
        v=float(q.get(k,d));lo=.5 if k=='frequency' else 0
        if not math.isfinite(v) or not lo<=v<=hi:raise ValueError('Invalid hybrid '+k)
        out[k]=v
    return out

def catalog():
    from .automotive import PRESETS as AUTO,normalize as auto_normalize
    return {name:auto_normalize({**AUTO[paint],'hybrid':{'pattern':pattern,'palette':palette,'patternBlend':0 if pattern=='Solid' else 1,'relief':relief,'effect':effect,'effectBlend':blend,'emission':1.5}}) for name,paint,pattern,palette,relief,effect,blend in ROWS}

def pattern_image(size,h,checkpoint):
    from .engine import generate
    if not h['patternBlend']:return None
    checkpoint();ratio=min(1,512/max(size));sz=tuple(max(1,round(v*ratio)) for v in size)
    return generate(sz,{**{k:h[k] for k in ('pattern','colors','scale','rotation','seed')},'detail':0,'finish':'Original'}).convert('RGB').resize(size,Image.Resampling.NEAREST)

def accent(size,h,checkpoint):
    from .effects import textures,normalize as fx_normalize,rgb
    if h['effect']=='None' or not h['effectBlend']:return None,None
    checkpoint();q=fx_normalize({'preset':h['effect'],'seed':h['seed'],'emission':h['emission']});b,e=textures(size,q,checkpoint)
    if e is not None:
        if h['tintGlow']:
            a=np.asarray(e,dtype=np.float32).max(axis=2)/255;e=Image.fromarray(np.uint8(a[...,None]*rgb(h['glowColor'])))
        e=e.point(lambda v:round(v*h['effectBlend']))
    return b,e

def finish(base,normal,h,checkpoint):
    from .workshop import relief_maps
    size=base.size;b,e=accent(size,h,checkpoint)
    if b is not None:base=Image.blend(base,b,h['effectBlend'])
    if h['relief']!='None' and (h['depth'] or h['surfaceBlend']):
        height,n=relief_maps(size,h,h['seed'],checkpoint)
        if h['depth']:
            if normal is not None:
                # Combine the existing orange-peel detail and relief in tangent space.
                a=np.asarray(normal.resize(n.size),np.float32)/127.5-1;v=np.asarray(n,np.float32)/127.5-1;v[...,:2]+=a[...,:2];v/=np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-6);n=Image.fromarray(np.uint8(np.clip(v*.5+.5,0,1)*255+.5))
            normal=n
        if h['surfaceBlend']:
            height=height.resize(size,Image.Resampling.BILINEAR)
            for y in range(0,size[1],128):
                checkpoint();box=(0,y,size[0],min(y+128,size[1]));a=np.asarray(base.crop(box),np.float32);z=np.asarray(height.crop(box),np.float32)/255;a*=1-h['surfaceBlend']*.45+h['surfaceBlend']*.72*z[...,None];base.paste(Image.fromarray(np.uint8(np.clip(a,0,255))),box[:2])
    return base,normal,e
