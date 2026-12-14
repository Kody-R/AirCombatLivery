"""Portable decorative surface maps; bounded, deterministic, offline."""
import base64, io, math, copy
import numpy as np
from PIL import Image

RELIEFS=('None','Embossed metal','Raised engraving','Recessed engraving','Carbon fiber','Forged carbon','Layered Damascus','Brushed titanium','Hammered metal','Metal flake','Crystalline')
RARITIES=('Common','Uncommon','Rare','Epic','Legendary','Mythic')
RARITY_COLORS=('#9ca3af','#65b879','#57a8ee','#b58aee','#e5b659','#ef718b')
MAPS=('emissive','metallic','roughness','normal','mask')
MIB=1024**2

def number(v,lo,hi):
    v=float(v)
    if not math.isfinite(v) or not lo<=v<=hi:raise ValueError('Invalid workshop value')
    return v

def decode_map(v):
    if not isinstance(v,str) or len(v)>3*MIB:raise ValueError('Workshop map exceeds 3 MiB encoded')
    raw=base64.b64decode(v.split(',',1)[-1],validate=True)
    with Image.open(io.BytesIO(raw)) as im:
        if im.format not in ('PNG','JPEG','WEBP') or max(im.size)>1024 or min(im.size)<1:raise ValueError('Workshop images limited to 1024px PNG/JPEG/WebP')
        return im.convert('RGB')

def normalize_workshop(q):
    from .effects import normalize, rgb
    if not isinstance(q,dict):raise ValueError('Invalid workshop')
    relief=q.get('relief','None');rarity=q.get('rarity','Common')
    if relief not in RELIEFS or rarity not in RARITIES:raise ValueError('Unknown relief or rarity')
    collection=str(q.get('collection','')).strip()[:80]
    maps=q.get('maps',{})
    if not isinstance(maps,dict) or set(maps)-set(MAPS) or any(not isinstance(v,str) for v in maps.values()) or sum(map(len,maps.values()))>4*MIB:raise ValueError('Workshop maps limited to 4 MiB encoded per effect')
    for v in maps.values():decode_map(v)
    mix=q.get('mix',[])
    if not isinstance(mix,list) or len(mix)>2:raise ValueError('At most two secondary effects')
    items=[]
    for item in mix:
        if not isinstance(item,dict) or not isinstance(item.get('effect'),dict) or 'workshop' in item['effect'] or 'automotive' in item['effect']:raise ValueError('Nested combinations not supported')
        items.append({'effect':normalize(item['effect']),'weight':number(item.get('weight',.5),0,1)})
    color=q.get('glowColor','#FFFFFF');rgb(color)
    return {'relief':relief,'depth':number(q.get('depth',.65),0,1),'surfaceBlend':number(q.get('surfaceBlend',.7),0,1),'frequency':number(q.get('frequency',1),.5,3),'rarity':rarity,'collection':collection,'maps':dict(maps),'mix':items,'glowColor':color,'tintGlow':bool(q.get('tintGlow',False)),'maskThreshold':number(q.get('maskThreshold',0),0,.99),'maskInvert':bool(q.get('maskInvert',False))}

def height_field(size,kind,seed=42,frequency=1,checkpoint=None):
    """At most 1024 squared relief samples, computed in 128-row tiles."""
    if kind not in RELIEFS:raise ValueError('Unknown relief')
    w,h=map(int,size)
    if min(w,h)<1 or max(w,h)>1024:raise ValueError('Relief map limited to 1024px')
    checkpoint=checkpoint or (lambda:None);rng=np.random.default_rng(seed);phase=rng.uniform(0,2*np.pi,4);centers=rng.uniform(-.1,1.1,(44,2));out=np.empty((h,w),np.float32)
    wave=lambda t:.5+.5*np.sin(t)
    for row in range(0,h,128):
        checkpoint();y,x=np.mgrid[row:min(row+128,h),:w].astype(np.float32);x=x/max(w,1)*frequency;y=y/max(h,1)*frequency
        if kind=='None':z=np.zeros_like(x)
        elif kind=='Embossed metal':z=(wave(x*35)*wave(y*35))**4
        elif kind in ('Raised engraving','Recessed engraving'):
            z=np.exp(-abs(np.sin(x*28+2*np.sin(y*21))*np.cos(y*28-2*np.sin(x*21)))*9)
            if kind=='Recessed engraving':z=1-z
        elif kind=='Carbon fiber':
            u=x*26;v=y*26;swap=(np.floor(u)+np.floor(v))%2==0;z=np.where(swap,wave(u*2*np.pi)*(.65+.35*wave(v*2*np.pi*4)),wave(v*2*np.pi)*(.65+.35*wave(u*2*np.pi*4)))
        elif kind=='Forged carbon':
            u=x*17+np.sin(y*35)*.3;v=y*22+np.cos(x*23)*.3;z=wave(np.floor(u)*12.13+np.floor(v)*78.2+phase[0])*.7+wave((u+v)*15)*.3
        elif kind=='Layered Damascus':z=wave((x+y*.4+np.sin(y*16+phase[0])*.075)*85+np.sin(x*13)*3)**2
        elif kind=='Brushed titanium':z=wave(y*650+np.sin(x*7)*.25)*(.55+.45*wave(y*83+phase[0]))
        elif kind in ('Hammered metal','Crystalline'):
            near=np.full_like(x,20);second=near.copy();index=np.zeros_like(x)
            for i,(cx,cy) in enumerate(centers):
                d=(x-cx)**2+(y-cy)**2;index=np.where(d<near,i,index);second=np.minimum(second,np.maximum(near,d));near=np.minimum(near,d)
            edge=np.sqrt(second)-np.sqrt(near)
            z=1-np.exp(-near*100) if kind=='Hammered metal' else np.clip(wave(index*1.77)*.55+np.clip(edge*7,0,1)*.45,0,1)
        elif kind=='Metal flake':z=wave(np.floor(x*155)*12.9898+np.floor(y*155)*78.233+phase[0])**12
        out[row:row+len(x)]=np.clip(z,0,1)
    return out

def relief_maps(size,q,seed,checkpoint=None):
    w,h=size;scale=min(1,1024/max(size));sz=(max(2,round(w*scale)),max(2,round(h*scale)))
    z=height_field(sz,q['relief'],seed,q['frequency'],checkpoint);dy,dx=np.gradient(z);strength=q['depth']*9*max(sz)/256
    n=np.stack([-dx*strength,dy*strength,np.ones_like(z)],axis=-1);n/=np.linalg.norm(n,axis=-1,keepdims=True)
    return Image.fromarray(np.uint8(z*255)),Image.fromarray(np.uint8(np.clip(n*.5+.5,0,1)*255+.5))

def composite_textures(base,em,size,q,checkpoint):
    from .effects import textures,rgb
    w=q['workshop']
    for item in w['mix']:
        weight=item['weight']
        if not weight:continue
        checkpoint();b,e=textures(size,item['effect'],checkpoint);base=Image.blend(base,b,weight)
        # Combine radiance in a shared intensity range (up to 4), rather than replacing the primary map.
        if em is not None or e is not None:
            em=Image.blend(em or Image.new('RGB',size),e or Image.new('RGB',size),weight)
    if w['relief']!='None' and w['surfaceBlend']:
        checkpoint();height,_=relief_maps(size,w,q['seed'],checkpoint);height=height.resize(size,Image.Resampling.BILINEAR);out=Image.new('RGB',size)
        for y in range(0,size[1],128):
            checkpoint();box=(0,y,size[0],min(y+128,size[1]));a=np.asarray(base.crop(box),np.float32);h=np.asarray(height.crop(box),np.float32)/255;a*=1-w['surfaceBlend']*.55+w['surfaceBlend']*.85*h[...,None];out.paste(Image.fromarray(np.uint8(np.clip(a,0,255))),(0,y))
        base=out
    if w['maps'].get('emissive'):em=decode_map(w['maps']['emissive']).resize(size,Image.Resampling.LANCZOS)
    if em is not None:
        if w['tintGlow']:
            from PIL import ImageOps
            em=ImageOps.colorize(em.convert('L'),'#000000',w['glowColor'])
        if w['maps'].get('mask'):
            mask=decode_map(w['maps']['mask']).convert('L').resize(size,Image.Resampling.BILINEAR);threshold=w['maskThreshold'];lut=[round(255*max(0,((1-i/255 if w['maskInvert'] else i/255)-threshold)/(1-threshold))) for i in range(256)];mask=mask.point(lut);em=Image.composite(em,Image.new('RGB',size),mask)
    return base,em

def effective_material(q):
    out=copy.deepcopy(q);w=out['workshop']
    for item in w['mix']:
        for k in ('metallic','roughness','iridescence','emission','clearcoat','chrome','brush'):
            out[k]=out[k]*(1-item['weight'])+item['effect'][k]*item['weight']
    return out

def attach_maps(d,b,m,p,q,checkpoint=None):
    """Append maps in base-color UV space; retain original material objects."""
    from .engine import png
    checkpoint=checkpoint or (lambda:None)
    w=q['workshop'];maps=w['maps'];info=p.get('baseColorTexture',{});size=(512,512)
    if info:
        t=d['textures'][info['index']];im=d['images'][t['source']];v=d['bufferViews'][im['bufferView']];off=v.get('byteOffset',0)
        with Image.open(io.BytesIO(bytes(b[off:off+v['byteLength']]))) as image:size=image.size
    scale=min(1,1024/max(size));size=tuple(max(2,round(x*scale)) for x in size)
    def add(im,name):
        checkpoint();data=png(im);b.extend(b'\0'*(-len(b)%4));offset=len(b);b.extend(data);views=d.setdefault('bufferViews',[]);views.append({'buffer':0,'byteOffset':offset,'byteLength':len(data)});images=d.setdefault('images',[]);images.append({'bufferView':len(views)-1,'mimeType':'image/png','name':name});ts=d.setdefault('textures',[]);tex={'source':len(images)-1}
        if info and 'sampler' in ts[info['index']]:tex['sampler']=ts[info['index']]['sampler']
        ts.append(tex);return {**info,'index':len(ts)-1}
    normal=decode_map(maps['normal']).resize(size,Image.Resampling.LANCZOS) if 'normal' in maps else relief_maps(size,w,q['seed'],checkpoint)[1] if w['relief']!='None' and w['depth'] else None
    if normal is not None:m['normalTexture']={**add(normal,'Rebel workshop normal'),'scale':1.0}
    if 'roughness' in maps or 'metallic' in maps:
        channels=[Image.new('L',size,255),*[decode_map(maps[k]).convert('L').resize(size,Image.Resampling.LANCZOS) if k in maps else Image.new('L',size,round(p.get(k+'Factor',1)*255)) for k in ('roughness','metallic')]]
        p['metallicRoughnessTexture']=add(Image.merge('RGB',channels),'Rebel workshop metallic roughness');p['metallicFactor']=p['roughnessFactor']=1.
    m.setdefault('extras',{})['rebelWorkshop']={k:w[k] for k in ('relief','rarity','collection')}
