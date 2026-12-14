"""Original deterministic decorative effects. Tiled UV generation, optional glTF PBR extensions.
No external assets or network. Preview lighting is an approximation, not a physical thin-film solver.
"""
import copy, math, re
import numpy as np
from PIL import Image

# name, category, motif, background, middle, highlight, metal, rough, iridescence, emission, coat
_ROWS = [
('Neon Circuit','Reactive','circuit','101725','155365','00F5DE',.35,.32,0,2.2,.45),
('Glitch Matrix','Reactive','glitch','100C22','9A22BE','3DFBFF',.3,.36,0,1.4,.25),
('Reactor Core','Reactive','reactor','121D18','26723B','C9FF38',.55,.3,0,2.5,.4),
('Voltage Surge','Reactive','voltage','11162C','343DD4','D8F8FF',.4,.3,.12,2,.5),
('Hologrid','Reactive','grid','101B33','3776AD','DF75FC',.7,.22,.55,1.15,.6),
('Prism Shift','Holographic','prism','5B16BA','12C4DC','FFE375',.8,.18,.95,0,.65),
('Aurora Fade','Holographic','aurora','101A47','23A88D','CD76EE',.68,.24,.85,0,.65),
('Oil Slick','Holographic','oil','132638','834196','C8D959',.95,.13,.92,0,.7),
('Opal Chrome','Holographic','opal','7290AE','F0DDEB','B5F4D8',.85,.17,.78,0,.8),
('Rainbow Foil','Holographic','foil','EF529E','21B9ED','FFF17A',.92,.16,1,0,.8),
('Mirror Gold','Luxury metals','solid','E9B34E','F3CE77','FFE9B0',1,.055,0,0,.65),
('Mirror Silver','Luxury metals','solid','BFC9D2','E4EAF1','F9FCFF',1,.055,0,0,.65),
('Black Chrome','Luxury metals','solid','272B34','444A54','A2B1BD',1,.09,0,0,.7),
('Rose Gold','Luxury metals','solid','BD7968','E8AC97','FFDAC7',1,.12,0,0,.6),
('Damascus Steel','Luxury metals','damascus','252B35','677985','D4DFE4',.96,.34,0,0,.25),
('Engraved Royal Gold','Luxury metals','engrave','322015','B37C2E','FFE3A2',.95,.25,0,0,.5),
('Titanium Blue','Luxury metals','titanium','10264D','3057B5','BA70CE',.95,.22,.4,0,.5),
('Obsidian Gold','Luxury metals','veins','12131B','715424','FFD784',.88,.24,0,0,.6),
('Molten Core','Elemental','lava','21141A','E23514','FFEA7A',.25,.5,0,2.3,.2),
('Plasma Burn','Elemental','plasma','211047','B5309B','8EFAFF',.35,.26,.15,1.9,.55),
('Frozen Pulse','Elemental','ice','163D62','589CCA','ECFFFF',.45,.36,.1,1.1,.4),
('Lightning Strike','Elemental','lightning','151C38','4D60C9','FCFDFF',.3,.36,0,2.4,.3),
('Toxic Mist','Elemental','mist','102519','377F3D','D4FF4D',.2,.46,0,.8,.3),
('Solar Flare','Elemental','solar','48122A','F64F1C','FFF4AC',.35,.32,0,1.7,.4),
('Comic Pop','Collector','comic','17315B','FA3E60','FFDE35',.1,.4,0,0,.5),
('Graffiti Strike','Collector','graffiti','24213A','D825B1','75F8D0',.15,.4,0,0,.4),
('Synthwave Sunset','Collector','sunset','241343','EA3B8B','FFB338',.35,.24,.12,.4,.6),
('Celestial Nebula','Collector','nebula','09142C','583FBA','F4A9E7',.35,.34,.1,.5,.45),
('Hazard Stripe X','Collector','hazard','202125','D38A16','FFDA32',.2,.5,0,0,.2),
('Anodized Candy','Collector','candy','702FC2','F73D95','6FFFE3',.88,.2,.35,0,.75),
]
PRESETS={}
for name,cat,motif,b,m,h,metal,rough,iri,glow,coat in _ROWS:
    PRESETS[name]={'category':cat,'motif':motif,'colors':['#'+b,'#'+m,'#'+h],'metallic':metal,'roughness':rough,'iridescence':iri,'emission':glow,'clearcoat':coat,'pearl':.35 if iri else 0.,'chrome':.7 if name.startswith('Mirror') else 0.,'brush':.65 if motif=='damascus' else 0.,'direction':0.,'anodize':.5 if motif in ('titanium','candy') else 0.,'highlight':'#'+h,'selective':True,'overlay':'None','blend':0.,'scale':1.,'seed':42,'environment':'Studio'}
CATEGORIES=list(dict.fromkeys(p['category'] for p in PRESETS.values()))
ENVIRONMENTS=('Studio','Daylight','Overcast','Hangar','Dusk','Inspection')
RANGES={'metallic':(0,1),'roughness':(.04,1),'iridescence':(0,1),'emission':(0,4),'clearcoat':(0,1),'pearl':(0,1),'chrome':(0,1),'brush':(0,1),'direction':(-180,180),'anodize':(0,1),'blend':(0,1),'scale':(.5,3)}

def rgb(v):
    if not isinstance(v,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',v):raise ValueError('Use #RRGGBB colors')
    return np.array(list(bytes.fromhex(v[1:])),np.float32)

def normalize(q):
    from .engine import PATTERNS
    if not isinstance(q,dict):raise ValueError('Invalid effect settings')
    name=q.get('preset','Neon Circuit')
    if name not in PRESETS:raise ValueError('Unknown effect preset')
    out={'preset':name,**copy.deepcopy(PRESETS[name])}
    for k,(lo,hi) in RANGES.items():
        v=float(q.get(k,out[k]));
        if not math.isfinite(v) or not lo<=v<=hi:raise ValueError('Invalid '+k)
        out[k]=v
    colors=q.get('colors',out['colors'])
    if not isinstance(colors,list) or len(colors)!=3:raise ValueError('Choose three effect colors')
    for v in colors:rgb(v)
    out['colors']=colors;out['highlight']=q.get('highlight',out['highlight']);rgb(out['highlight'])
    out['seed']=int(q.get('seed',out['seed']))
    if not 0<=out['seed']<=2147483647:raise ValueError('Seed out of range')
    out['selective']=bool(q.get('selective',True));out['overlay']=q.get('overlay','None');out['environment']=q.get('environment','Studio')
    if out['overlay'] not in ['None',*PATTERNS] or out['environment'] not in ENVIRONMENTS:raise ValueError('Invalid overlay or lighting')
    if "automotive" in q:
        from .automotive import normalize as auto_normalize, carrier
        a=auto_normalize(q["automotive"]);out.update(carrier(a));out["automotive"]=a
        if "workshop" in q:raise ValueError("Use separate automotive and workshop layers")
    if "workshop" in q:
        from .workshop import normalize_workshop
        out["workshop"]=normalize_workshop(q["workshop"])
    return out

def textures(size,q,checkpoint=None):
    """Generate full-resolution UV base and selective sRGB emissive map, 128-row work tiles."""
    q=normalize(q);w,h=map(int,size)
    if 'automotive' in q:
        from .automotive import full_maps
        base,_,_,em=full_maps(size,q['automotive'],checkpoint);return base,em
    if min(w,h)<1 or max(w,h)>2048:raise ValueError('Effect textures limited to 2048px')
    checkpoint=checkpoint or (lambda:None);rng=np.random.default_rng(q['seed']);phase=rng.uniform(0,6.283,4);cols=np.stack([rgb(c) for c in q['colors']]);hi=rgb(q['highlight']);base=np.empty((h,w,3),np.uint8);emit=np.empty_like(base) if q['emission'] else None
    k=q['motif'];s=q['scale'];a=math.radians(q['direction']);pi=np.pi
    centers=rng.uniform(-.12,1.12,(35 if k=='lava' else 17,2)).astype(np.float32)
    # Piecewise jagged branches, sampled identically regardless of tile size.
    bolt_y=np.linspace(0,1,22);bolt_x=.47+np.cumsum(rng.uniform(-.075,.075,len(bolt_y)));bolt_x=np.clip(bolt_x,.16,.84)
    for row in range(0,h,128):
        checkpoint();y,x=np.mgrid[row:min(row+128,h),:w].astype(np.float32);x=x/w*s;y=y/h*s
        warp=np.sin(x*11+phase[0])*.065+np.cos(y*14+phase[1])*.055;u=x+warp;v=y+np.sin(x*8+y*3+phase[2])*.09
        wave=lambda t:(np.sin(t)+1)*.5
        if k=='solid':f=np.full_like(x,.5)
        elif k=='circuit':
            gx=x*9;gy=y*13;cx=np.floor(gx);cy=np.floor(gy);f=np.maximum((abs(gx%1-.5)<.06)*(gy%1<.78),(abs(gy%1-.5)<.07)*(gx%1>.18)).astype(float);f=np.maximum(f,((gx%1-.5)**2+(gy%1-.5)**2<.018)*.8);f*=.65+.35*wave(cx*1.7+cy*2.3+phase[0])
        elif k=='glitch':f=wave(np.floor(x*9)*2.7+np.floor(y*46)*1.7+phase[0])*(.25+.75*(wave(np.floor(y*19)*2.2+phase[1])>.55))
        elif k=='reactor':r=np.hypot(x-.5,y-.5);f=np.maximum(np.exp(-((r-.19)*38)**2),np.exp(-((r-.32)*48)**2));f=np.maximum(f,(np.abs(np.sin(np.arctan2(y-.5,x-.5)*8))<.13)*np.exp(-r*2))
        elif k=='voltage':f=np.exp(-abs(np.sin((u+v*.55)*31+phase[0]))*12)
        elif k=='grid':f=np.maximum(np.exp(-abs(np.sin(x*37))*18),np.exp(-abs(np.sin(y*37))*18))*.8+wave(x*9+y*12)*.2
        elif k=='prism':f=((np.floor(x*7)+np.floor(y*8)*3+((x*7%1)>(y*8%1))*2)%7)/6
        elif k=='aurora':f=wave((v+x*.28)*12+np.sin(x*8+phase[0])*2.5)
        elif k=='oil':f=wave((u+v*.35)*24+np.sin(v*12+phase[1])*2.6)
        elif k=='opal':f=np.clip(.5+np.sin(u*13+phase[0])*.24+np.cos(v*17)*.22+np.sin((x+y)*24)*.08,0,1)
        elif k=='foil':f=wave(x*64+y*31+np.sin(y*34)*2)*.7+wave((x+y)*8)*.3
        elif k=='damascus':f=wave((u+v*.42)*55+np.sin(v*17+phase[1])*3)
        elif k=='engrave':f=np.exp(-abs(np.sin(x*28+2*np.sin(y*25))*np.cos(y*28-2*np.sin(x*25)))*8)
        elif k=='titanium':f=wave(y*7+x*3+np.sin(x*20)*.15+phase[0])
        elif k in ('veins','lava'):
            near=np.full_like(x,10);second=np.full_like(x,10)
            # Nearest two Voronoi sites without allocating an H x W x site tensor.
            for cx,cy in centers:
                dist=(u-cx)**2+(v-cy)**2;second=np.minimum(second,np.maximum(near,dist));near=np.minimum(near,dist)
            edge=np.sqrt(second)-np.sqrt(near);core=np.exp(-edge*(45 if k=='lava' else 95))
            f=np.clip(core*.94+(.08+.10*wave(x*63+y*41))*np.minimum(1,near*30),0,1)
            if k=='veins':f=f**1.35
        elif k=='plasma':f=wave((u-v)*26+np.sin((x+y)*18)*3)**3
        elif k=='ice':f=((np.floor(u*11)+np.floor(v*13)*3+((u*11%1+v*13%1)>1)*2)%5)/4;f=np.maximum(f,np.exp(-abs((u*11%1+v*13%1)-1)*24))
        elif k=='lightning':
            xx=x%s;yy=y%s;yy=yy/s;xx=xx/s;main=np.interp(yy,bolt_y,bolt_x);f=np.exp(-abs(xx-main)*90)
            for idx,side in ((4,-1),(9,1),(13,-1)):
                t=yy-bolt_y[idx];branch=bolt_x[idx]+side*t*.88+.035*np.sin(t*75)*(t>0);mask=(t>=0)&(t<.28);f=np.maximum(f,np.exp(-abs(xx-branch)*130)*mask*np.clip(1-t*2,0,1))
        elif k=='mist':f=np.clip(.48+.27*np.sin(u*11+phase[0])+.24*np.cos(v*17+phase[2])+.12*np.sin((x+y)*39),0,1)**2
        elif k=='solar':r=np.hypot(x-.3,y-.25);f=wave(r*31+np.sin(np.arctan2(y-.25,x-.3)*12)*1.2)**.7
        elif k=='comic':f=np.where(np.hypot(x*27%1-.5,y*27%1-.5)<.20+.18*wave(x*10+y*7),1.,np.where(np.sin(x*8+y*4)>0,.52,.05))
        elif k=='graffiti':f=np.where(wave(np.floor((x+y*.7)*11)*2.7+np.floor((y-x*.35)*7)*1.9)>.5,.85,.12);f=np.maximum(f,np.exp(-abs(np.sin((x-y*.4+warp)*37))*22))
        elif k=='sunset':f=np.clip(1-y/(s+.01),0,1);f=np.where((y>.52*s)&(y*32%1<.23),f*.28,f)
        elif k=='nebula':f=np.clip(.4+np.sin(u*12+phase[0])*.26+np.cos(v*16+phase[1])*.26,0,1);stars=(wave(np.floor(x*180)*12.9898+np.floor(y*180)*78.233)> .9995);f=np.where(stars,1,f)
        elif k=='hazard':f=np.where(((x+y)*8%1)<.46,.92,.04)
        elif k=='candy':f=wave((u+v)*19+np.sin(v*9)*2)
        else:raise ValueError('Invalid effect motif')
        f=np.clip(f,0,1).astype(np.float32);t=np.minimum(f*2,1)[...,None];r=np.maximum(f*2-1,0)[...,None];c=cols[0]*(1-t)+cols[1]*t;c=c*(1-r)+cols[2]*r
        if q['pearl']:c=c*(1-q['pearl']*.25)+hi*wave((x-y)*13)[...,None]*q['pearl']*.25
        if q['anodize']:c=c*(1-q['anodize']*.3)+hi*wave(y*8+x*5)[...,None]*q['anodize']*.3
        if q['brush']:c*=1-q['brush']*.16*wave((x*math.sin(a)+y*math.cos(a))*w*2.4)[...,None]
        base[row:row+len(x)]=np.uint8(np.clip(c,0,255))
        if emit is not None:
            mask=np.clip((f-.59)/.41,0,1)**1.5 if q['selective'] else np.ones_like(f);emit[row:row+len(x)]=np.uint8(np.clip(hi*mask[...,None],0,255))
    im=Image.fromarray(base);em=Image.fromarray(emit) if emit is not None else None
    if q['overlay']!='None' and q['blend']:
        from .engine import generate
        checkpoint();sz=tuple(max(1,round(v*min(1,512/max(size)))) for v in size);overlay=generate(sz,{'pattern':q['overlay'],'colors':q['colors'],'seed':q['seed'],'detail':0,'finish':'Original'}).resize(size,Image.Resampling.LANCZOS);im=Image.blend(im,overlay,q['blend'])
    if "workshop" in q:
        from .workshop import composite_textures
        im,em=composite_textures(im,em,size,q,checkpoint)
    return im,em

def sample(q,size=256,shape='panel'):
    if size not in (96,128,256,384):raise ValueError('Invalid sample size')
    if shape not in ('sphere','cylinder','panel'):raise ValueError('Invalid sample object')
    q=normalize(q);base,em=textures((size,size),q);y,x=np.mgrid[:size,:size].astype(np.float32);x=(x-size/2)/(size*.44);y=(y-size/2)/(size*.44);z=np.sqrt(np.maximum(0,1-x*x-(y*y if shape=='sphere' else 0))) if shape!='panel' else np.ones_like(x);mask=(x*x+y*y<=1) if shape=='sphere' else (abs(x)<=1)&(abs(y)<=1)
    ambient={'Studio':.43,'Daylight':.62,'Overcast':.75,'Hangar':.32,'Dusk':.22,'Inspection':.8}[q['environment']];light=np.clip(ambient+.55*(z-.5*x-.38*y),.1,1.3);c=np.asarray(base,np.float32)*light[...,None];spec=np.exp(-((x+.3)**2+(y+.37)**2)/(q['roughness']*.55+.025));c+=spec[...,None]*255*(.08+.45*q['metallic']+.3*q['chrome']+.15*q['clearcoat']);c+=np.asarray(rgb(q['highlight']))*(1-z[...,None])*.22*q['iridescence'];
    if shape!='panel':
        reflection=np.exp(-((x+.33+z*.12)/(.05+q['roughness']*.28))**2)
        c+=reflection[...,None]*rgb(q['colors'][2])*(q['metallic']*.65+q['chrome']*.35);c*=1-(1-z[...,None])*.28*q['metallic']
    if 'workshop' in q:
        from .workshop import relief_maps,decode_map,effective_material
        w=q['workshop'];normal=decode_map(w['maps']['normal']).resize((size,size),Image.Resampling.BILINEAR) if 'normal' in w['maps'] else relief_maps((size,size),w,q['seed'])[1] if w['relief']!='None' and w['depth'] else None
        if normal is not None:
            n=np.asarray(normal,np.float32)/127.5-1;light=np.clip(.5+.55*(n[...,2]-.65*n[...,0]-.45*n[...,1]),.15,1.3);c*=light[...,None]
        q=effective_material(q)
    if em is not None:c+=np.asarray(em,np.float32)*min(2,q['emission'])*.65
    out=np.full((size,size,3),[21,30,41],np.uint8);out[mask]=np.uint8(np.clip(c[mask],0,255));return Image.fromarray(out)

def attach(g,target,meshes,q,em,opacity,checkpoint=None,prepared=None):
    """Clone the selected material and append only new buffers. Other users stay untouched."""
    from .engine import encode, png
    d=copy.deepcopy(g.doc);b=bytearray(g.binary);m=copy.deepcopy(d['materials'][target]);p=m.setdefault('pbrMetallicRoughness',{});ext=m.setdefault('extensions',{});q=normalize(q)
    if 'KHR_materials_unlit' in ext:raise ValueError('Effects require a lit material')
    if 'workshop' in q:
        from .workshop import effective_material
        q=effective_material(q)
    opacity=float(opacity);metal=q['metallic']+(1-q['metallic'])*q['chrome'];rough=max(.04,q['roughness']*(1-.75*q['chrome']))
    p['metallicFactor']=float(p.get('metallicFactor',1))*(1-opacity)+metal*opacity;p['roughnessFactor']=float(p.get('roughnessFactor',1))*(1-opacity)+rough*opacity
    if opacity>=.999:p.pop('metallicRoughnessTexture',None)
    def extension(key,values):
        ext[key]=values;used=d.setdefault('extensionsUsed',[])
        if key not in used:used.append(key)
    extension('KHR_materials_iridescence',{'iridescenceFactor':q['iridescence']*opacity,'iridescenceIor':1.3,'iridescenceThicknessMinimum':100.,'iridescenceThicknessMaximum':400.})
    extension('KHR_materials_clearcoat',{'clearcoatFactor':q['clearcoat']*opacity,'clearcoatRoughnessFactor':rough})
    if q['brush']:extension('KHR_materials_anisotropy',{'anisotropyStrength':q['brush']*opacity,'anisotropyRotation':math.radians(q['direction'])%(2*math.pi)})
    if em is not None and opacity>0:
        data=png(em);b.extend(b'\0'*(-len(b)%4));offset=len(b);b.extend(data);views=d.setdefault('bufferViews',[]);views.append({'buffer':0,'byteOffset':offset,'byteLength':len(data)});images=d.setdefault('images',[]);images.append({'bufferView':len(views)-1,'mimeType':'image/png','name':'Rebel selective emission'});textures=d.setdefault('textures',[]);info=copy.deepcopy(p.get('baseColorTexture',{}));tex={'source':len(images)-1};old=textures[info['index']] if 'index' in info else {}
        if 'sampler' in old:tex['sampler']=old['sampler']
        textures.append(tex);info['index']=len(textures)-1;m['emissiveTexture']=info;m['emissiveFactor']=[min(1.,q['emission']*opacity)]*3
        extension('KHR_materials_emissive_strength',{'emissiveStrength':max(1.,q['emission']*opacity)})
    else:
        m.pop('emissiveTexture',None);m['emissiveFactor']=[0,0,0];ext.pop('KHR_materials_emissive_strength',None)
    if 'workshop' in q:
        from .workshop import attach_maps
        attach_maps(d,b,m,p,q,checkpoint)
    if 'automotive' in q:
        from .automotive import attach_maps as auto_attach
        auto_attach(d,b,m,p,q['automotive'],checkpoint,prepared,opacity)
    m.setdefault('extras',{})['rebelSpecialEffect']={'preset':q['preset'],'previewEnvironment':q['environment']};m['name']=m.get('name','Material')+' · '+q['preset'];idx=len(d['materials']);d['materials'].append(m)
    for mi in meshes:
        for pr in d['meshes'][mi]['primitives']:
            if pr.get('material')==target:pr['material']=idx
    d['buffers'][0]['byteLength']=len(b);return encode(d,bytes(b),g.other),idx
