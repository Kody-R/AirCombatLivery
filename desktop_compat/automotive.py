"""Portable automotive coating formulas and deterministic tiled PBR maps.
The standard GLB approximates multilayer coatings; custom metadata adds viewer-only effects.
"""
import copy, math
import numpy as np
from PIL import Image

_ROWS={
'Solid Gloss':'Jet Black:111318 Arctic White:f3f2ec Racing Red:c51424 Royal Blue:1744aa British Green:154a34 Sunburst Yellow:ffd126 Competition Orange:ff6b16 Vintage Cream:ded2ad Burgundy:651c38 Petrol Blue:195563',
'Metallic':'Midnight Blue:233c69 Gunmetal:59616a Titanium Silver:a8b3bf Emerald Metallic:167b51 Copper Metallic:b96e44 Champagne Metallic:c5b38c Ruby Metallic:ac2444 Electric Blue:147ccd Violet Metallic:7854a9 Steel Grey:79858f',
'Pearlescent':'Diamond White:f1eee4 Ice Blue Pearl:b9dce8 Amethyst Pearl:9b78ce Jade Pearl:6eb49c Rose Pearl:e4a6b5 Golden Pearl:dfcc86 Black Cherry Pearl:512033 Ocean Pearl:267c9d Coral Pearl:e18c7b Moonstone Pearl:a5a9bc',
'Candy':'Candy Apple Red:cf092e Candy Sapphire:124fd6 Candy Tangerine:ed6513 Candy Grape:8623b3 Candy Lime:75cf13 Candy Teal:00a99a Candy Pink:e62c91 Candy Gold:e5ac13 Candy Cherry:8d143a Candy Root Beer:7a3c20',
'Chameleon':'Venom Shift:3c903e/843da2 Ocean Shift:1388b1/ddaf52 Dragon Shift:b92338/a47d38 Aurora Shift:28bca0/6d48b6 Midnight Shift:18356c/932e77 Phoenix Shift:c33120/ffd345 Arctic Shift:c3e6f3/b48fd3 Scarabaeus:1b7250/c2a94d Cosmic Shift:354aab/d848a2 Obsidian Shift:202631/348f80',
'Heavy Metal Flake':'Disco Silver:bac7d3 Galaxy Purple:713ac8 Copper Sparkle:d67b46 Electric Sparkle:2289ea Ruby Sparkle:c42645 Emerald Sparkle:209d64 Gold Rush:d0a43c Pink Stardust:e65fa8 Black Diamond:292f37 Orange Fire:f58b19',
'Satin & Frozen':'Frozen Bronze:93795e Satin Titanium:828b94 Frozen Blue:466d91 Satin Olive:66735b Frozen White:e2e4e6 Satin Copper:b07457 Frozen Violet:786987 Satin Burgundy:7f404f Frozen Teal:4e8586 Satin Graphite:414951',
'Matte':'Matte Black:25282c Matte Graphite:4e535a Matte Sand:b4a185 Matte Olive:59644e Matte Burgundy:773e4b Matte Navy:30465c Matte White:e5e5e0 Matte Orange:c76a37 Matte Slate:6e7d87 Matte Plum:645269',
'Chrome & Plated':'Liquid Silver:c4cbd1 Liquid Gold:d9b14e Black Chrome:3a4149 Liquid Copper:be7953 Rose Chrome:d39c92 Platinum:b7b5ac Blue Chrome:5382ca Red Chrome:b73d50 Purple Chrome:8a60c3 Green Chrome:449f7d',
'Prismatic':'Diamond Prism:e0e8ef/b9a0e6 Rainbow Chrome:3bc7be/f18cca Holographic Black:25283b/78a0de Solar Prism:ebad3e/e95d75 Ocean Prism:267fc0/67d6b5 Opal Prism:e2e1d5/a2e0d3 Neon Prism:b3d944/e459bc Cosmic Prism:5947ad/f19cb3 Fire Prism:df4527/edcd42 Ice Prism:8ed1ea/d9b2ec'}
# metallic, roughness, gloss, coat, density, size, candy, pearl, shift
_TYPES={'Solid Gloss':(0,.28,.9,.9,0,.1,0,0,0),'Metallic':(.55,.27,.87,.9,.36,.18,0,0,0),'Pearlescent':(.19,.25,.92,.94,.28,.12,0,.65,.22),'Candy':(.65,.19,.96,1,.25,.16,.82,0,0),'Chameleon':(.56,.22,.92,.95,.12,.13,0,.45,.9),'Heavy Metal Flake':(.68,.3,.85,.92,.72,.65,0,.15,0),'Satin & Frozen':(.32,.48,.3,.48,.12,.15,0,0,0),'Matte':(0,.85,.05,0,0,.1,0,0,0),'Chrome & Plated':(1,.055,.98,.7,0,.1,0,0,0),'Prismatic':(.72,.18,.94,.95,.44,.38,0,.6,1)}
LAYOUTS=('None','Single stripe','Double stripe','Offset stripe','Tapered stripe','Hot rod flames','Tribal flames','Ghost flames','Two-tone','Three-tone','Nose-to-tail fade','Wingtip fade','Pinstriping')
AXES=('+Z','-Z','+X','-X')
import re
PRESETS={}
for category,rows in _ROWS.items():
    for name,colors in re.findall(r'([^:]+):([0-9a-f]{6}(?:/[0-9a-f]{6})?)',rows):
        name=name.strip();parts=colors.split('/');metal,rough,gloss,coat,density,size,candy,pearl,shift=_TYPES[category]
        PRESETS[name]={'preset':name,'category':category,'base':'#'+parts[0],'undercoat':'#C5C9D0' if candy else '#20242B','pearlColor':'#'+(parts[1] if len(parts)>1 else 'DCE9FF'),'shiftColors':['#'+(parts[1] if len(parts)>1 else 'DCE9FF'),'#D7A9FA','#63E1CA'],'flakeColor':'#E5E9F2','metallic':metal,'roughness':rough,'gloss':gloss,'clearcoat':coat,'flakeDensity':density,'flakeSize':size,'candyDepth':candy,'pearl':pearl,'shift':shift,'orangePeel':0.,'layout':'None','graphicColor':'#F1E8D2','thirdColor':'#26313D','graphicMetallic':.1,'graphicRoughness':.24,'graphicWidth':.12,'graphicBlend':1.,'forward':'+Z','seed':42}
RANGES={k:(0.,1.) for k in ('metallic','gloss','clearcoat','flakeDensity','flakeSize','candyDepth','pearl','shift','orangePeel','graphicMetallic','graphicBlend')};RANGES.update(roughness=(.04,1),graphicRoughness=(.04,1),graphicWidth=(.02,.4))

def normalize(q):
    from .effects import rgb
    if not isinstance(q,dict) or q.get('preset','Midnight Blue') not in PRESETS:raise ValueError('Unknown automotive paint')
    o=copy.deepcopy(PRESETS[q.get('preset','Midnight Blue')]);o.update({k:q[k] for k in o if k in q and k!='category'})
    for k,(lo,hi) in RANGES.items():
        o[k]=float(o[k]);
        if not math.isfinite(o[k]) or not lo<=o[k]<=hi:raise ValueError('Invalid automotive '+k)
    for k in ('base','undercoat','pearlColor','flakeColor','graphicColor','thirdColor'):rgb(o[k])
    if not isinstance(o['shiftColors'],list) or not 2<=len(o['shiftColors'])<=4:raise ValueError('Choose 2–4 shift colors')
    for c in o['shiftColors']:rgb(c)
    if o['layout'] not in LAYOUTS or o['forward'] not in AXES:raise ValueError('Invalid layout or orientation')
    o['seed']=int(o['seed']);
    if not 0<=o['seed']<=2147483647:raise ValueError('Seed outside range')
    if "hybrid" in q:
        from .hybrid import normalize as hybrid_normalize
        o["hybrid"]=hybrid_normalize(q["hybrid"])
    return o

def carrier(q):
    q=normalize(q)
    return {'preset':'Mirror Gold','automotive':q,'colors':[q['base'],q['pearlColor'],q['flakeColor']],'highlight':q['pearlColor'],'metallic':q['metallic'],'roughness':q['roughness'],'clearcoat':q['clearcoat'],'iridescence':q['shift'],'emission':q.get('hybrid',{}).get('emission',0) if q.get('hybrid',{}).get('effect','None')!='None' and q['hybrid']['effectBlend'] else 0,'chrome':0,'pearl':0,'brush':0,'anodize':0,'seed':q['seed']}

def mask_for(x,y,z,q):
    w=q['graphicWidth'];k=q['layout'];a=abs(x)
    if k=='None':return np.zeros_like(x),np.zeros_like(x)
    if k=='Single stripe':m=a<w*.5
    elif k=='Double stripe':m=abs(a-w*.63)<w*.35
    elif k=='Offset stripe':m=abs(x-.19)<w*.5
    elif k=='Tapered stripe':m=a<w*(.15+.7*np.clip(z+.5,0,1))
    elif k in ('Hot rod flames','Tribal flames','Ghost flames'):
        t=np.clip(z+.5,0,1);v=(x*7+.15*np.sin(z*12))%1;shape=(1-abs(v-.5)*2)**(2 if k=='Tribal flames' else .7);m=np.clip((t-.22-shape*.65)*30,0,1);m=m*(.24 if k=='Ghost flames' else 1)
    elif k=='Two-tone':m=y<0
    elif k=='Three-tone':return (y<-.08).astype(np.float32)*q['graphicBlend'],(y>.08).astype(np.float32)*q['graphicBlend']
    elif k=='Nose-to-tail fade':m=np.clip(z+.5,0,1)
    elif k=='Wingtip fade':m=np.clip(a*2,0,1)
    elif k=='Pinstriping':m=abs(a-w)<.009
    return np.asarray(m,np.float32)*q['graphicBlend'],np.zeros_like(x)

def full_maps(size,q,checkpoint=None,coords=None):
    from .effects import rgb
    q=normalize(q);w,h=map(int,size)
    if min(w,h)<1 or max(w,h)>2048:raise ValueError('Automotive maps limited to 2048px')
    checkpoint=checkpoint or (lambda:None);base=np.empty((h,w,3),np.uint8);mr=np.empty_like(base);normal=np.empty_like(base) if q['orangePeel'] else None
    col=rgb(q['base'])/255;under=rgb(q['undercoat'])/255;pearl=rgb(q['pearlColor'])/255;flake=rgb(q['flakeColor'])/255;graphic=rgb(q['graphicColor'])/255;third=rgb(q['thirdColor'])/255
    hybrid=q.get('hybrid');pattern=None
    if hybrid:
        from .hybrid import pattern_image
        pattern=pattern_image((w,h),hybrid,checkpoint)
    # Candy coat: approximate Beer-Lambert colored absorption over reflective undercoat.
    depth=q['candyDepth'];candy=under*np.exp(-depth*3*(1-col))*(.8+.2*col);col=col*(1-depth)+candy*depth
    for row in range(0,h,128):
        checkpoint();iy,ix=np.mgrid[row:min(row+128,h),:w].astype(np.float32);u=ix/w;v=iy/h
        cells= max(20,round(260-220*q['flakeSize']));cx=np.floor(u*cells);cy=np.floor(v*cells);rnd=np.sin(cx*12.9898+cy*78.233+q['seed']%997)*43758.5453;rnd=rnd-np.floor(rnd);dots=(rnd>1-q['flakeDensity']*.38)*np.clip(1-2*np.hypot(u*cells%1-.5,v*cells%1-.5),0,1);dots=dots.astype(np.float32)
        c=np.broadcast_to(col,(*u.shape,3)).copy()
        if pattern is not None:
            pigment=np.asarray(pattern.crop((0,row,w,row+len(u))),np.float32)/255
            pigment=pigment*(1-depth)+under*np.exp(-depth*3*(1-pigment))*(.8+.2*pigment)*depth
            c=c*(1-hybrid['patternBlend'])+pigment*hybrid['patternBlend']
        c=c*(1-dots[...,None]*.65)+flake*dots[...,None]*.65;c=c*(1-q['pearl']*.09)+pearl*q['pearl']*.09
        if coords is None:x=u-.5;y=.5-v;z=.5-v
        else:x,y,z=np.moveaxis(coords[row:row+len(u)],-1,0)
        m,t=mask_for(x,y,z,q);c=c*(1-m[...,None])+graphic*m[...,None];c=c*(1-t[...,None])+third*t[...,None];metal=np.clip(q['metallic']+dots*.22,0,1);rough=np.clip(q['roughness']-dots*.09,.04,1);weight=np.maximum(m,t);metal=metal*(1-weight)+q['graphicMetallic']*weight;rough=rough*(1-weight)+q['graphicRoughness']*weight
        base[row:row+len(u)]=np.uint8(np.clip(c,0,1)*255+.5);mr[row:row+len(u)]=np.uint8(np.stack([np.ones_like(m),rough,metal],-1)*255+.5)
        if normal is not None:
            a=u*290+np.sin(v*179)*.7;b=v*310+np.cos(u*157)*.6;nx=np.cos(a)*np.sin(b)*q['orangePeel']*.18;ny=np.sin(a)*np.cos(b)*q['orangePeel']*.18;n=np.stack([nx,ny,np.sqrt(np.maximum(0,1-nx*nx-ny*ny))],-1);normal[row:row+len(u)]=np.uint8((n*.5+.5)*255+.5)
    base=Image.fromarray(base);mr=Image.fromarray(mr);normal=Image.fromarray(normal) if normal is not None else None;em=None
    if hybrid:
        from .hybrid import finish
        base,normal,em=finish(base,normal,hybrid,checkpoint)
    return base,mr,normal,em

def maps(size,q,checkpoint=None,coords=None):
    return full_maps(size,q,checkpoint,coords)[:3]

def sample(q,size=128,angle=25):
    from .effects import rgb
    q=normalize(q)
    if size not in (96,128,256,384):raise ValueError('Invalid sample size')
    angle=float(angle)
    if not math.isfinite(angle) or not -90<=angle<=90:raise ValueError('Invalid lighting angle')
    b,m,n,em=full_maps((size,size),q);c=np.asarray(b,np.float32)/255;mr=np.asarray(m,np.float32)/255;y,x=np.mgrid[:size,:size].astype(np.float32);x=(x-size/2)/(size*.45);y=(y-size/2)/(size*.45);z=np.sqrt(np.maximum(0,1-x*x-y*y));mask=x*x+y*y<=1
    shift=np.asarray([rgb(k)/255 for k in q['shiftColors']]);t=np.clip((1-z)*(len(shift)-1),0,len(shift)-1);i=np.minimum(t.astype(int),len(shift)-2);mix=shift[i]*(1-(t-i)[...,None])+shift[i+1]*(t-i)[...,None];c=c*(1-q['shift']*(1-z[...,None])*.7)+mix*q['shift']*(1-z[...,None])*.7
    lx=math.sin(math.radians(angle))*.6;rough=mr[...,1];metal=mr[...,2];light=np.clip(.4+.65*(z-.25*y+.15*x),.15,1.15);spec=np.exp(-((x-lx)**2+(y+.36)**2)/(.025+rough*.5));stripe=np.exp(-((x-lx+.22*z)/(.035+rough*.26))**2);c=c*light[...,None]*(1-metal[...,None]*.25)+spec[...,None]*(.08+metal[...,None]*.42)+stripe[...,None]*(.12*metal[...,None]+q['clearcoat']*q['gloss']*.52);c+=np.asarray(rgb(q['pearlColor'])/255)*(1-z[...,None])*.15*q['pearl'];
    if n is not None and q.get('hybrid'):
        v=np.asarray(n.resize((size,size)),np.float32)/127.5-1;c*=np.clip(.65+.4*(v[...,2]-.65*v[...,0]-.45*v[...,1]),.2,1.4)[...,None]
    if em is not None:c+=np.asarray(em,np.float32)/255*min(2,q['hybrid']['emission'])*.65
    out=np.full((size,size,3),[23,31,41],np.uint8);out[mask]=np.uint8(np.clip(c[mask],0,1)*255);return Image.fromarray(out)

def attach_maps(d,b,m,p,q,checkpoint=None,prepared=None,opacity=1):
    from .engine import png
    checkpoint=checkpoint or (lambda:None);info=p.get('baseColorTexture',{});size=(512,512)
    if info:
        import io
        t=d['textures'][info['index']];im=d['images'][t['source']];v=d['bufferViews'][im['bufferView']];off=v.get('byteOffset',0)
        with Image.open(io.BytesIO(bytes(b[off:off+v['byteLength']]))) as image:size=image.size
    _,mr,normal=prepared if prepared is not None else maps(size,q,checkpoint)
    # Blend map properties with prior scalar values for partial layer opacity.
    if opacity<1:
        prior=Image.new('RGB',mr.size,(255,round(p.get('roughnessFactor',1)*255),round(p.get('metallicFactor',1)*255)));mr=Image.blend(prior,mr,opacity)
    def add(im,name):
        checkpoint();data=png(im);b.extend(b'\0'*(-len(b)%4));off=len(b);b.extend(data);views=d.setdefault('bufferViews',[]);views.append({'buffer':0,'byteOffset':off,'byteLength':len(data)});images=d.setdefault('images',[]);images.append({'bufferView':len(views)-1,'mimeType':'image/png','name':name});ts=d.setdefault('textures',[]);tex={'source':len(images)-1};
        if info and 'sampler' in ts[info['index']]:tex['sampler']=ts[info['index']]['sampler']
        ts.append(tex);return {**info,'index':len(ts)-1}
    p['metallicRoughnessTexture']=add(mr,'Rebel automotive metallic roughness');p['metallicFactor']=p['roughnessFactor']=1.
    if normal is not None:m['normalTexture']={**add(normal,'Rebel automotive orange peel'),'scale':opacity}
    m['extensions']['KHR_materials_clearcoat']['clearcoatRoughnessFactor']=max(.04,1-q['gloss']);m['extensions']['KHR_materials_iridescence']['iridescenceFactor']=max(q['shift'],q['pearl']*.45)*opacity
    m.setdefault('extras',{})['rebelAutomotive']={**q,'opacity':opacity}
