"""Seeded procedural camouflage and artistic surface treatments."""
import numpy as np
from PIL import Image,ImageFilter,ImageDraw,ImageFont
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree
from .catalog import FAMILIES,FINISHES
from .showcase import field as showcase_field, REVISED, ARTISTIC
NEW_PATTERNS=sum(FAMILIES.values(),[])
BLENDS=['Overlay','Intersection','Alternating','Accents','Nested','Multiply']
LAB_DEFAULT={'secondary':'None','secondary_scale':55,'secondary_softness':0,'secondary_opacity':35,'secondary_colors':None,'secondary_weights':None,'blend':'Overlay','complexity':50,'secondary_complexity':50,'size_variation':0,'directional_stretch':100,'contrast':100,'desaturation':0,'field_applied':0,'weathering':0,'gradient':0,'low_visibility':0}

def validate(s):
    from .engine import PATTERNS
    if s['secondary'] not in ['None',*PATTERNS] or s['blend'] not in BLENDS:raise ValueError('Invalid secondary pattern or blend')
    for k,lo,hi in [('secondary_scale',5,100),('directional_stretch',25,400),('contrast',0,150)]+[(k,0,100) for k in ['secondary_softness','secondary_opacity','complexity','secondary_complexity','size_variation','desaturation','field_applied','weathering','gradient','low_visibility']]:
        s[k]=int(s[k]);
        if not lo<=s[k]<=hi:raise ValueError(k+' outside range')
    import re
    colors=s['secondary_colors'];weights=s['secondary_weights']
    if colors is not None and (not isinstance(colors,list) or not 1<=len(colors)<=8 or any(not isinstance(c,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',c) for c in colors)):raise ValueError('Invalid secondary colors')
    if weights is not None and (not isinstance(weights,list) or len(weights)!=len(colors or s['colors']) or any(not isinstance(v,(int,float)) or not np.isfinite(v) or v<=0 for v in weights)):raise ValueError('Invalid secondary weights')
    return s

def field_pattern(size,s):
    w,h=size; cols=np.array([tuple(bytes.fromhex(c[1:])) for c in s['colors']],np.float32);n=len(cols);rng=np.random.default_rng(s['seed']);k=s['pattern'];g=max(2,round((3+24*(1-s['scale']/105))*(.65+s['complexity']/100))); y,x=np.mgrid[:h,:w].astype(np.float32);x/=max(w,1);y/=max(h,1);ang=np.deg2rad(s['rotation']);x,y=(x-.5)*np.cos(ang)+(y-.5)*np.sin(ang)+.5,-(x-.5)*np.sin(ang)+(y-.5)*np.cos(ang)+.5;x/=s['directional_stretch']/100
    def noise(a,b=None,step=False,xx=None,yy=None):
        a=max(2,int(a));b=max(2,int(b or a));grid=rng.random((b,a),dtype=np.float32);xx=x if xx is None else xx;yy=y if yy is None else yy;return map_coordinates(grid,[yy*b,xx*a],order=0 if step else 1,mode='grid-wrap',prefilter=False)
    a=noise(g);b=noise(g*2);c=noise(g*5);d=noise(g*9);v=s['size_variation']/100
    if v:x=x+(a-.5)*v*.2;y=y+(b-.5)*v*.2;a=noise(g);b=noise(g*2)
    def stripe(freq,warp=1,diag=0):return (np.sin((y+diag*x)*freq*2*np.pi+warp*(a-.5)*5)+1)/2
    def cells(factor=1,jitter=1,aspect=1):
        count=max(6,int(g*g*factor));pts=rng.random((count,2));q=np.stack([x%1,(y%1)*aspect],axis=-1);pts[:,1]*=aspect;dist,idx=cKDTree(pts).query(q,k=2);values=rng.random(count);return values[idx[...,0]],dist[...,0],dist[...,1]-dist[...,0]
    if k=='Brushstroke':f=.75*noise(g//3,g*4)+.25*c
    elif k=='Lizard':f=.7*stripe(g*.65,2)+.3*b
    elif k=='Rainfall':f=.72*noise(g*9,g*2,True)+.28*a
    elif k=='Flecktarn':f=.45*a+.55*noise(g*7,g*7,True)
    elif k=='Marshland':f=.75*a+.25*d
    elif k=='Multiscale':f=.65*a+.35*c
    elif k=='Brushwood':f=.6*stripe(g*.7,3,.7)+.4*noise(g*3,g//2)
    elif k=='Sandstorm':f=.75*stripe(g*.4,1,.38)+.25*b
    elif k=='Tundra':f=.75*a+.25*b;f=np.round(f*8)/8
    elif k=='Frostbite':f=.5*c+.5*np.abs(np.sin((x+y)*g*3+a*7))
    elif k=='Volcanic':f=.6*np.abs(2*a-1)+.4*c
    elif k=='Sandstone':f=.8*stripe(g*.5,1.3,.16)+.2*c
    elif k=='Coastal Reef':f=.6*b+.4*np.abs(2*a-1)
    elif k=='Stormcloud':f=.9*a+.1*b
    elif k=='Spray Paint':f=.75*a+.2*b+.05*d
    elif k=='Stencil Mesh':f=.55*a+.45*(np.sin(x*g*12)*np.sin(y*g*12)>.2)
    elif k in ('Reptilian','Dragon Scale','Hexagonal'):
        freq=g*(2.5 if k=='Reptilian' else 1.1 if k=='Dragon Scale' else 1.7); yy=y*freq;xx=x*freq*1.15+(np.floor(yy)%2)*.5;u=xx%1-.5;vv=yy%1-.5;dist=np.maximum(np.abs(u),np.abs(vv)*.65+np.abs(u)*.5) if k=='Hexagonal' else np.sqrt(u*u+vv*vv*(1.6 if k=='Reptilian' else .8));f=.55*noise(freq,freq,True)+.30*(1-np.clip(dist*2,0,1))+.15*a
    elif k=='Topographic':f=.5*a+.5*(np.sin(a*g*4*np.pi)>.65)
    elif k=='Digital Tiger':f=.75*stripe(g*.7,2,0)+.25*b;f=map_coordinates(f,[np.floor(np.arange(h)[:,None]/max(1,h//(g*5)))*max(1,h//(g*5))+np.zeros((h,w)),np.floor(np.arange(w)[None,:]/max(1,w//(g*5)))*max(1,w//(g*5))+np.zeros((h,w))],order=0)
    elif k=='Digital Splinter':f=.7*noise(g*2,g*2,True,xx=x+y*.65,yy=y-x*.2)+.3*noise(g,g,True)
    elif k=='Micro Digital':f=.6*noise(g*7,g*7,True)+.4*a
    elif k=='Macro Digital':f=.85*noise(max(2,g//2),max(2,g//2),True)+.15*noise(g,g,True)
    elif k=='Shattered Glass':f,_,edge=cells(1.6,aspect=1.4);f=.8*f+.2*(edge<.008)
    elif k=='Carbon Mist':f=.35*a+.65*d
    elif k=='Warpaint':f=.8*stripe(g*.35,2.8,.35)+.2*c
    elif k=='Distressed Stencil':f=.65*noise(g,g,True)+.35*d
    elif k=='Ghost Stripe':f=.7*stripe(g*.5,.5,.1)+.3*a
    elif k=='Facet':f=(np.floor(x*g)+np.floor(y*g)*3+(x*g%1+y*g%1>1)*2)%7/6+.08*b
    elif k=='Fractured Slate':f,_,_=cells(.6,aspect=2.0)
    elif k=='Quantum Fragment':f=.55*noise(g*3,g*2,True,xx=x+y*.5)+.45*(a>.55)
    elif k=='Mosaic':f=.85*noise(g*1.7,g*1.7,True)+.15*b
    elif k=='Voronoi':f,_,_=cells(1)
    elif k=='Tessellation':f=((np.floor(x*g)*2+np.floor(y*g)*3+(x*g%1>y*g%1))%5)/4+.03*a
    elif k=='Adaptive Gradient':f=.6*y+.4*a
    elif k=='Phantom':f=.8*a+.2*stripe(g*.4,.5)
    elif k=='Circuit':f=.7*noise(g,g,True)+.3*((x*g%1<.12)|(y*g%1<.12))
    elif k=='Shatterwave':f=.65*stripe(g*.65,1.5,.8)+.35*noise(g*3,g,True)
    elif k=='Obsidian':f,_,edge=cells(1.2,aspect=2.5);f=.9*f+.1*(edge<.004)
    elif k=='Monolith':f=.9*noise(max(2,g//3),max(2,g//3),True)+.1*a
    elif k=='Spectral':f=.6*a+.4*noise(g//2)
    elif k=='Vector':f=.8*stripe(g*.8,.2,1.5)+.2*noise(g//2)
    elif k=='Anomaly':f=.5*a+.5*noise(g*2,g*2,True,xx=x+a*.3,yy=y+b*.2)
    else:raise ValueError('Unknown procedural field')
    if n==1:out=np.broadcast_to(cols[0],(h,w,3))
    else:
        weights=np.array(s.get('weights') or [.42]+[.58/(n-1)]*(n-1));q=np.cumsum(weights/weights.sum())[:-1]
        if k=='Adaptive Gradient':
            rank=np.clip(f,0,1)*(n-1);out=np.stack([np.interp(rank,np.arange(n),cols[:,i]) for i in range(3)],axis=-1)
        else:out=cols[np.searchsorted(np.quantile(f,q),f)]
    im=Image.fromarray(np.uint8(np.clip(out,0,255)));soft=s['softness']
    if k in ('Stormcloud','Spray Paint'):soft=max(soft,25 if k=='Stormcloud' else 10)
    return im.filter(ImageFilter.GaussianBlur(max(size)*soft/20000)) if soft else im

def generate_lab(size,s,legacy,imported=None):
    if max(size)>1536 and imported is None:
        reduced=tuple(max(1,round(x*1536/max(size))) for x in size);return generate_lab(reduced,s,legacy).resize(size,Image.Resampling.BILINEAR)
    def one(s,im=None):
        if s['pattern'] in REVISED+ARTISTIC and im is None:return showcase_field(size,s)
        if s['pattern'] in NEW_PATTERNS and im is None:return field_pattern(size,s)
        ss=dict(s);ss['scale']=int(np.clip(ss['scale']*(1.2-ss['complexity']*.004),5,100))
        p=legacy(size,ss,im)
        if ss['directional_stretch']!=100 or ss['size_variation']:
            w,h=size;y,x=np.mgrid[:h,:w].astype(np.float32);x=(x-w/2)/(ss['directional_stretch']/100)+w/2;x+=np.sin(y/max(h,1)*10)*w*ss['size_variation']/1000;arr=np.asarray(p);p=Image.fromarray(arr[np.intp(y)%h,np.intp(x)%w])
        return p
    p=one(s,imported);arr=np.asarray(p,dtype=np.float32);base=arr.copy();h,w=arr.shape[:2];rng=np.random.default_rng(s['seed']^0x92acf);rng2=np.random.default_rng(s['seed']^0x2371)
    def noise(grid):return np.asarray(Image.fromarray(rng.integers(0,256,(grid,grid),dtype=np.uint8)).resize(size,Image.Resampling.BILINEAR),np.float32)/255
    if s['secondary']!='None':
        sec=one({**s,'pattern':s['secondary'],'scale':s['secondary_scale'],'softness':s['secondary_softness'],'complexity':s['secondary_complexity'],'seed':s['seed']^0x9e3779b9,'colors':s['secondary_colors'] or s['colors'],'weights':s['secondary_weights']});b=np.asarray(sec,np.float32);mix=s['secondary_opacity']/100;mode=s['blend'];m=noise(8)
        if mode=='Intersection':mask=(m>.5)&(base.mean(2)<np.median(base.mean(2)))
        elif mode=='Alternating':mask=m>.5
        elif mode=='Accents':mask=b.mean(2)<=np.quantile(b.mean(2),.25)
        elif mode=='Nested':mask=np.linalg.norm(base-np.array(tuple(bytes.fromhex(s['colors'][0][1:]))),axis=2)>10
        else:mask=np.ones((h,w))
        if mode=='Multiply':b=base*b/255
        alpha=mask[...,None]*mix;arr=base*(1-alpha)+b*alpha
    if s['gradient']:arr*=1+(np.linspace(-.22,.22,h)[:,None,None])*s['gradient']/100
    finish=FINISHES.get(s['finish'],(0,None,100,0,0));contrast=s['contrast']/100*finish[2]/100*(1-s['low_visibility']*.008);mean=arr.mean((0,1));arr=mean+(arr-mean)*contrast;gray=arr@np.array([.299,.587,.114]);des=s['desaturation']/100;arr=arr*(1-des)+gray[...,None]*des
    if s['field_applied']:
        a=np.clip((noise(14)-.35)*2,0,1)[...,None]*s['field_applied']/100;arr=arr*(1-a)+np.array(tuple(bytes.fromhex(s['colors'][0][1:])))*a
    weather=max(s['weathering'],finish[3])/100
    if weather:arr=arr*(1-weather*.12)+weather*(noise(22)[...,None]-.3)*32
    if finish[4]:arr+=rng2.normal(0,finish[4]/3,(h,w,1))
    return Image.fromarray(np.uint8(np.clip(arr,0,255)))

def contact_sheet(entries,columns=4,tile=192,decode_image=lambda x:None):
    from .engine import generate
    rows=(len(entries)+columns-1)//columns;im=Image.new('RGB',(columns*tile,rows*(tile+30)), '#20262b');draw=ImageDraw.Draw(im);font=ImageFont.load_default()
    for i,e in enumerate(entries):
        x=i%columns*tile;y=i//columns*(tile+30);im.paste(generate((tile-8,tile-8),e['settings'],decode_image(e.get('imported'))),(x+4,y+4));draw.text((x+6,y+tile),e.get('name','Pattern')[:28],font=font,fill='white')
    return im
