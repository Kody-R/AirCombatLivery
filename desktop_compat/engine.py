"""Non-destructive GLB editing and repeatable UV-space camouflage."""
import base64, copy, io, json, struct, re
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

PALETTES = {
 'Desert':['#c7ad80','#887252','#624c38','#e4d5b7'],
 'Woodland':['#747b4c','#414c35','#827052','#292e26'],
 'Arctic':['#e8e9e7','#a5aeb4','#69747c','#303940'],
 'Oceanic':['#8ca5b4','#4b708e','#30455b','#192e43'],
 'Stealth':['#45474b','#33363a','#212428','#56595d'],
 'Aggressor':['#a8aeb2','#637e9a','#354c6a','#d4d9de'],
 'Vietnam SEA':['#b49a68','#536047','#344635','#797b62'],
 'Low visibility':['#a4a9ae','#858e96','#656e76','#bbc0c5'],
 'Choco Chip':['#d6bc8e','#b69a73','#7b5a40','#e6d8b8','#2e2926'],
}
from .catalog import CURATED, FINISHES, PLATED_FINISHES
from .lab import NEW_PATTERNS, LAB_DEFAULT, validate, generate_lab
PALETTES.update(CURATED)
PATTERNS=['Organic','Digital','Splinter','Tiger stripe','Geometric','Choco chip','Two tone','Solid']+NEW_PATTERNS
DEFAULT={'pattern':'Organic','colors':PALETTES['Desert'],'scale':69,'rotation':190,'seed':42,'opacity':100,'detail':65,'softness':0,'resolution':0,'protect_dark':False,'finish':'Original'}

def png(im):
    f=io.BytesIO(); im.save(f,format='PNG'); return f.getvalue()

def settings(raw):
    s={**DEFAULT,**LAB_DEFAULT,**raw}
    if s['pattern'] not in PATTERNS: raise ValueError('Unknown pattern')
    if not isinstance(s['colors'],list) or not 1<=len(s['colors'])<=8 or not all(isinstance(c,str) and re.fullmatch(r'#[0-9a-fA-F]{6}',c) for c in s['colors']): raise ValueError('Use 1–8 six-digit HEX colors')
    for k,lo,hi in [('scale',5,100),('rotation',0,360),('seed',0,2**32-1),('opacity',0,100),('detail',0,100),('softness',0,100)]:
        s[k]=int(s[k]);
        if not lo<=s[k]<=hi: raise ValueError(f'{k} outside range')
    if s.get('weights') is not None:
        weights=s['weights']
        if not isinstance(weights,list) or len(weights)!=len(s['colors']) or any(not isinstance(v,(int,float)) or not np.isfinite(v) or v<=0 for v in weights):raise ValueError('Color weights must be positive, one per color')
    s['resolution']=int(s['resolution'])
    if s['resolution'] not in (0,512,1024,2048,4096,8192): raise ValueError('Unsupported resolution')
    if s['finish'] not in ('Original','Matte','Satin','Gloss',*FINISHES): raise ValueError('Unknown finish')
    return validate(s)

from functools import lru_cache
@lru_cache(maxsize=12)
def _cached_pattern(size,raw_json):
    return _generate_uncached(size,json.loads(raw_json))

def generate(size,raw,imported=None):
    if imported is None and max(size)<=1024:
        return _cached_pattern(tuple(size),json.dumps(settings(raw),sort_keys=True)).copy()
    return _generate_uncached(size,raw,imported)

def _generate_uncached(size,raw,imported=None):
    s=settings(raw)
    # Preserve exact legacy behavior for unchanged legacy settings.
    if s['pattern'] not in NEW_PATTERNS and all(s[k]==v for k,v in LAB_DEFAULT.items()) and s['finish'] in ('Original','Matte','Satin','Gloss'):return _legacy_generate(size,s,imported)
    return generate_lab(size,s,_legacy_generate,imported)

def _legacy_generate(size,raw,imported=None):
    s=settings(raw); w,h=size;
    if max(size)>2048 and imported is None:
        reduced=tuple(max(1,round(x*2048/max(size))) for x in size)
        return _legacy_generate(reduced,s).resize(size,Image.Resampling.NEAREST if s['pattern'] in ('Digital','Splinter','Geometric') and not s['softness'] else Image.Resampling.BILINEAR)
    rng=np.random.default_rng(s['seed']); cols=np.array([tuple(bytes.fromhex(c[1:])) for c in s['colors']],dtype=np.uint8); n=len(cols)
    if imported is not None:
        im=imported.convert('RGB').resize((w,h),Image.Resampling.LANCZOS)
        if s['rotation']%360: im=im.rotate(s['rotation'],resample=Image.Resampling.BICUBIC,fillcolor=tuple(cols[0]))
        return im
    if n==1 or s['pattern']=='Solid': return Image.new('RGB',size,tuple(cols[0]))
    # Work in a square covering the rotated output, then crop. Noise is seeded.
    dim=max(2,int(np.ceil(np.hypot(w,h)))); grid=max(3,round(45*(1-s['scale']/105)+3)); kind=s['pattern']
    def noise(g,method=Image.Resampling.BICUBIC):
        return np.asarray(Image.fromarray(rng.integers(0,256,(g,g),dtype=np.uint8)).resize((dim,dim),method),dtype=np.float32)/255
    if kind=='Digital': field=noise(grid*2,Image.Resampling.NEAREST)*.75+noise(grid,Image.Resampling.NEAREST)*.25
    elif kind in ('Splinter','Geometric'):
        # Polygonal regions: random colored Voronoi cells / triangular subdivisions.
        small=max(128,min(768,dim)); yy,xx=np.mgrid[0:small,0:small].astype(np.float32)/small
        nearest=np.full((small,small),np.inf,np.float32); idx=np.zeros((small,small),np.uint8)
        for i in range(grid*grid//2+6):
            x,y=rng.random(2); dist=(xx-x)**2+(yy-y)**2*(1.7 if kind=='Splinter' else 1)
            hit=dist<nearest; nearest[hit]=dist[hit]; idx[hit]=rng.choice(n,p=np.asarray(s['weights'])/sum(s['weights'])) if s.get('weights') else rng.integers(n)
        im=Image.fromarray(cols[idx]).resize((dim,dim),Image.Resampling.NEAREST)
        field=None
    elif kind=='Tiger stripe':
        y=np.arange(dim,dtype=np.float32)[:,None]/dim; field=(np.sin(y*grid*2*np.pi+noise(max(3,grid//2))*8)+1)/2
    elif kind=='Two tone': field=np.broadcast_to(np.linspace(0,1,dim,dtype=np.float32)[:,None],(dim,dim)); n=2
    else: field=noise(grid)*.8+noise(grid*3)*.2
    if field is not None:
        # Quantile thresholds favor the base color and yield balanced accents.
        weights=np.asarray(s.get('weights') or ([.42]+[.58/(n-1)]*(n-1)),float)[:n]; q=np.cumsum(weights/weights.sum())[:-1]
        idx=np.searchsorted(np.quantile(field,q),field); im=Image.fromarray(cols[idx])
    if kind=='Choco chip':
        from PIL import ImageDraw
        draw=ImageDraw.Draw(im); count=grid*grid*2; r=max(2,dim//(grid*16))
        for _ in range(count):
            x,y=rng.integers(0,dim,2); rr=int(rng.integers(r,max(r+1,r*3))); draw.ellipse((x-rr,y-rr,x+rr,y+rr),fill=tuple(cols[-1])); draw.ellipse((x-rr,y-rr,x+rr//2,y+rr//2),fill=tuple(cols[-2]))
    if s['rotation']%360: im=im.rotate(s['rotation'],resample=Image.Resampling.NEAREST if kind=='Digital' else Image.Resampling.BILINEAR)
    x=(dim-w)//2; y=(dim-h)//2; im=im.crop((x,y,x+w,y+h))
    if s['softness']: im=im.filter(ImageFilter.GaussianBlur(max(w,h)*s['softness']/20000))
    return im

def composite(original, pattern, raw, mask=None):
    s=settings(raw); original=original.convert('RGBA').resize(pattern.size,Image.Resampling.LANCZOS)
    if max(pattern.size)>4096:
        # Use global luminance statistics and filter, but process float arrays in stripes.
        lumim=original.convert('L'); lowim=lumim.filter(ImageFilter.GaussianBlur(max(pattern.size)/100)); hist=lumim.histogram(mask=original.getchannel('A').point(lambda x:255 if x else 0)); cum=np.cumsum(hist); ref=max(24,float(np.searchsorted(cum,cum[-1]*.65))) if cum[-1] else 128
        m=mask.convert('L').resize(pattern.size,Image.Resampling.LANCZOS) if mask else None; out=Image.new('RGBA',pattern.size); w,h=pattern.size
        for y in range(0,h,128):
            box=(0,y,w,min(y+128,h)); a=np.asarray(original.crop(box),np.float32); p=np.asarray(pattern.crop(box).convert('RGB'),np.float32); lum=np.asarray(lumim.crop(box),np.float32); low=np.asarray(lowim.crop(box),np.float32); detail=np.clip((lum-low)*.8+(lum-ref)*.35,-110,65)*s['detail']/100; p=np.clip(p+detail[:,:,None],0,255); weight=np.full(lum.shape,s['opacity']/100,np.float32)
            if s['protect_dark']:weight*=np.clip((lum-25)/45,0,1)
            if m:weight*=np.asarray(m.crop(box),np.float32)/255
            rgb=a[:,:,:3]*(1-weight[:,:,None])+p*weight[:,:,None]; out.paste(Image.fromarray(np.dstack((np.clip(rgb,0,255),a[:,:,3])).astype(np.uint8)),(0,y))
        return out
    a=np.asarray(original,dtype=np.float32); p=np.asarray(pattern.convert('RGB'),dtype=np.float32)
    # Retain luminance variations (baked lines and wear) but remove original hue.
    lum=np.asarray(original.convert('L'),dtype=np.float32); low=np.asarray(original.convert('L').filter(ImageFilter.GaussianBlur(max(pattern.size)/100)),dtype=np.float32)
    reference=max(24,float(np.percentile(lum[a[:,:,3]>0],65))) if np.any(a[:,:,3]>0) else 128
    detail=np.clip((lum-low)*.8+(lum-reference)*.35,-110,65)*s['detail']/100
    p=np.clip(p+detail[:,:,None],0,255); weight=np.full(lum.shape,s['opacity']/100,np.float32)
    if s['protect_dark']: weight*=np.clip((lum-25)/45,0,1)
    if mask is not None: weight*=np.asarray(mask.convert('L').resize(pattern.size,Image.Resampling.LANCZOS),dtype=np.float32)/255
    rgb=a[:,:,:3]*(1-weight[:,:,None])+p*weight[:,:,None]
    return Image.fromarray(np.dstack((np.clip(rgb,0,255),a[:,:,3])).astype(np.uint8),'RGBA')

class GLB:
    def __init__(self,data):
        if len(data)<20: raise ValueError('Truncated GLB')
        magic,version,length=struct.unpack_from('<4sII',data)
        if magic!=b'glTF' or version!=2 or length!=len(data): raise ValueError('Expected a valid GLB 2.0 file')
        pos=12; chunks=[]
        while pos<len(data):
            if pos+8>len(data): raise ValueError('Truncated chunk header')
            size,typ=struct.unpack_from('<I4s',data,pos); pos+=8
            if size%4 or pos+size>len(data): raise ValueError('Invalid GLB chunk length')
            chunks.append((typ,data[pos:pos+size])); pos+=size
        if not chunks or chunks[0][0]!=b'JSON': raise ValueError('Missing JSON chunk')
        self.doc=json.loads(chunks[0][1]); self.binary=next((x for t,x in chunks if t==b'BIN\0'),b''); self.other=[(t,x) for t,x in chunks[1:] if t!=b'BIN\0']
        if self.doc.get('asset',{}).get('version')!='2.0': raise ValueError('Expected glTF 2.0')
        buffers=self.doc.get('buffers',[])
        if len(buffers)!=1 or buffers[0].get('uri') or buffers[0]['byteLength']>len(self.binary): raise ValueError('Only self-contained single-buffer GLBs are supported')
        self.binary=self.binary[:buffers[0]['byteLength']]
        if any(i.get('uri') and not i['uri'].startswith('data:') for i in self.doc.get('images',[])): raise ValueError('External image files are not supported')
    def image(self,index):
        d=self.doc; image=d['images'][index]
        if 'bufferView' in image:
            v=d['bufferViews'][image['bufferView']]; start=v.get('byteOffset',0); data=self.binary[start:start+v['byteLength']]
        elif image.get('uri','').startswith('data:'): data=base64.b64decode(image['uri'].split(',',1)[1])
        else: raise ValueError('Image is not embedded')
        with Image.open(io.BytesIO(data)) as im: return im.convert('RGBA')
    def usages(self,mat):
        d=self.doc; nodes=d.get('nodes',[]); parents={c:i for i,n in enumerate(nodes) for c in n.get('children',[])}
        def path(i):
            labels=[]; seen=set()
            while i not in seen:
                seen.add(i); labels.append(nodes[i].get('name',f'Node {i}'))
                if i not in parents: break
                i=parents[i]
            return ' / '.join(reversed(labels[:2]))
        results=[]
        for mi,m in enumerate(d.get('meshes',[])):
            ids=[pi for pi,p in enumerate(m['primitives']) if p.get('material')==mat]
            if ids:
                names=[path(i) for i,n in enumerate(nodes) if n.get('mesh')==mi]; results.append({'mesh':mi,'name':' | '.join(names) or m.get('name',f'Mesh {mi}'),'primitives':ids})
        return results
    def info(self):
        d=self.doc; mats=[]; image_info={}
        for i,m in enumerate(d.get('materials',[])):
            p=m.get('pbrMetallicRoughness',{}); tex=p.get('baseColorTexture'); size=None; error=None
            if tex:
                try:
                    idx=d['textures'][tex['index']]['source']
                    if idx not in image_info:
                        try:image_info[idx]=(list(self.image(idx).size),None)
                        except Exception as e:image_info[idx]=(None,str(e))
                    size,error=image_info[idx]
                except Exception as e: error=str(e)
            mats.append({'index':i,'name':m.get('name',f'Material {i}'),'size':size,'alpha':m.get('alphaMode','OPAQUE'),'normal': 'normalTexture' in m,'error':error,'meshes':self.usages(i)})
        return {'asset':d.get('asset',{}),'materials':mats,'meshCount':len(d.get('meshes',[])),'images':len(d.get('images',[])),'warnings':d.get('extensionsRequired',[])}
    def paint(self,mat,raw,meshes=None,imported=None,mask=None,prepared=None):
        s=settings(raw); d=copy.deepcopy(self.doc);
        if not isinstance(mat,int) or not 0<=mat<len(d.get('materials',[])): raise ValueError('Invalid material index')
        m=d['materials'][mat]; p=m.setdefault('pbrMetallicRoughness',{}); tex=p.get('baseColorTexture'); factor=p.get('baseColorFactor',[1,1,1,1]); usages=self.usages(mat); valid={u['mesh'] for u in usages}; chosen=valid if meshes is None else set(meshes)
        if not chosen or not chosen<=valid: raise ValueError('Select at least one valid mesh')
        uv=(tex or {}).get('extensions',{}).get('KHR_texture_transform',{}).get('texCoord',(tex or {}).get('texCoord',0))
        for mi in chosen:
            for prim in d['meshes'][mi]['primitives']:
                if prim.get('material')==mat and f'TEXCOORD_{uv}' not in prim.get('attributes',{}): raise ValueError(f'Mesh {mi} lacks required TEXCOORD_{uv}')
        if tex:
            oldtex=d['textures'][tex['index']]; source=oldtex.get('source')
            if source is None or any(k in oldtex.get('extensions',{}) for k in ('KHR_texture_basisu','EXT_texture_webp','MSFT_texture_dds')): raise ValueError('Compressed/alternate base textures are not supported')
            orig=self.image(source)
        else: oldtex={}; orig=Image.new('RGBA',(1024,1024),'white')
        # Base factor is linear RGB; convert to sRGB multiplier by applying in linear space.
        arr=np.asarray(orig,dtype=np.float32)/255; rgb=arr[:,:,:3]; lin=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)*np.asarray(factor[:3]); arr[:,:,:3]=np.where(lin<=.0031308,lin*12.92,1.055*np.maximum(lin,0)**(1/2.4)-.055); arr[:,:,3]*=factor[3]; orig=Image.fromarray(np.uint8(np.clip(arr,0,1)*255+.5),'RGBA')
        size=orig.size
        if s['resolution']:
            ratio=s['resolution']/max(size); size=tuple(max(1,round(x*ratio)) for x in size)
        if max(size)>8192: raise ValueError('Set output resolution to 8192 or lower')
        pat=generate(size,s,imported) if prepared is None else prepared[1]; painted=composite(orig,pat,s,mask) if prepared is None else prepared[0]; data=png(painted)
        binary=bytearray(self.binary); binary.extend(b'\0'*(-len(binary)%4)); offset=len(binary); binary.extend(data)
        views=d.setdefault('bufferViews',[]); views.append({'buffer':0,'byteOffset':offset,'byteLength':len(data)})
        images=d.setdefault('images',[]); images.append({'bufferView':len(views)-1,'mimeType':'image/png','name':'Rebel Livery base color'})
        textures=d.setdefault('textures',[]); nt={'source':len(images)-1,'name':'Rebel Livery texture'}
        if 'sampler' in oldtex: nt['sampler']=oldtex['sampler']
        textures.append(nt); p['baseColorTexture']={**(tex or {}),'index':len(textures)-1}; p['baseColorFactor']=[1,1,1,1]
        if s['finish']!='Original':
            # Keep the original metallic-roughness texture, but scale its roughness.
            f=FINISHES.get(s['finish'])
            p['roughnessFactor']=f[0] if f else {'Matte':1.0,'Satin':.65,'Gloss':.22}[s['finish']]
            if f and f[1] is not None:p['metallicFactor']=f[1]
            # Plating is an explicit uniform metallic override on selected meshes only.
            if s['finish'] in PLATED_FINISHES:p.pop('metallicRoughnessTexture',None)
        if chosen!=valid:
            # Only selected mesh primitives receive a cloned material.
            d['materials'][mat]=copy.deepcopy(self.doc['materials'][mat]); m['name']=m.get('name',f'Material {mat}')+' · Rebel Livery'; newmat=len(d['materials']); d['materials'].append(m)
            for mi in chosen:
                for prim in d['meshes'][mi]['primitives']:
                    if prim.get('material')==mat: prim['material']=newmat
        d['buffers'][0]['byteLength']=len(binary)
        d['asset'].setdefault('extras',{})['rebelLivery']={'version':'0.5.0','modified':'Base color camouflage','material':mat,'meshes':sorted(chosen),'settings':s}
        return encode(d,bytes(binary),self.other),data,png(pat)

def encode(d,binary,other=()):
    j=json.dumps(d,separators=(',',':'),ensure_ascii=False).encode(); j+=b' '*(-len(j)%4); binary+=b'\0'*(-len(binary)%4)
    chunks=[(b'JSON',j),(b'BIN\0',binary),*other]; body=b''.join(struct.pack('<I4s',len(x),t)+x for t,x in chunks); return struct.pack('<4sII',b'glTF',2,12+len(body))+body
