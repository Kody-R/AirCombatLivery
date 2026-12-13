"""Original artwork, projected RGBA decals, and cosmetic wear. No external assets."""
import math, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

INSIGNIA = ['US star and bars','British roundel','French roundel','German cross','Japanese roundel','Canadian maple','Australian roundel','Italian roundel','Swedish crowns','Finnish roundel','Indian roundel','Brazilian roundel','Solari crest','Verdant crest','Compass shield','Falcon shield','Wolf shield','Lightning shield','Shark mouth','Tiger teeth','Rescue arrow','Danger intake','Ejection seat','No step','Fuel','Ground here','Tail code','Serial number','Custom text','Polish checkerboard','Norwegian roundel','Danish roundel','Swiss cross','Greek roundel','Spanish roundel','Turkish roundel','South Korean roundel','Ukrainian roundel','Custom emblem']

def color(v):
    if not isinstance(v,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',v):raise ValueError('Use #RRGGBB colors')
    return v

def font(size):
    for name in ('DejaVuSans-Bold.ttf','arialbd.ttf','Arial Bold.ttf'):
        try:return ImageFont.truetype(name,size)
        except OSError:pass
    return ImageFont.load_default(size=size)

def artwork(spec):
    kind=spec.get('kind','Custom text'); text=str(spec.get('text',''))[:48]; fg=color(spec.get('fg','#e4e6e4')); bg=color(spec.get('bg','#35485c')); accent=color(spec.get('accent','#a44b45')); low=bool(spec.get('low',False)); im=Image.new('RGBA',(512,512)); d=ImageDraw.Draw(im)
    def circle(r,c):d.ellipse((256-r,256-r,256+r,256+r),fill=c)
    def star(cx,cy,r,c,n=5):d.polygon([(cx+math.sin(i*math.pi/n)*r*(1 if i%2==0 else .43),cy-math.cos(i*math.pi/n)*r*(1 if i%2==0 else .43)) for i in range(n*2)],fill=c)
    def label(t,y=256,size=82,c=None):
        f=font(size)
        while size>12 and d.textlength(t,font=f)>470:size-=4;f=font(size)
        d.text((256,y),t,font=f,anchor='mm',fill=c or fg,stroke_width=0)
    def rounds(cs):
        for r,c in zip((220,150,76),cs):circle(r,c)
    if kind not in INSIGNIA:raise ValueError('Unknown marking')
    if kind=='US star and bars':
        d.rectangle((15,178,497,334),fill='#233956');d.rectangle((32,200,480,312),fill='#f1f0e8');d.rectangle((32,246,480,266),fill='#a83e3e');circle(155,'#233956');star(256,256,142,'#f1f0e8')
    elif kind in ['British roundel','French roundel','Italian roundel','Finnish roundel','Indian roundel','Australian roundel']:
        cs={'British roundel':['#263d70','#eeeae2','#a63f42'],'French roundel':['#ae4141','#eeeae2','#34578a'],'Italian roundel':['#a94440','#eeeae2','#3b7552'],'Finnish roundel':['#eeeae2','#3562a1','#eeeae2'],'Indian roundel':['#bd7739','#eeeae2','#3c7547'],'Australian roundel':['#294577','#eeeae2','#eeeae2']}[kind];rounds(cs)
        if kind=='Australian roundel':d.polygon([(172,279),(230,246),(205,204),(236,217),(253,249),(320,247),(362,207),(341,260),(288,291),(298,324),(271,324),(258,290),(218,309)],fill='#a9403e')
    elif kind in ('Norwegian roundel','Danish roundel','Greek roundel','Spanish roundel','Turkish roundel','Ukrainian roundel'):
        cs={'Norwegian roundel':['#a43d46','#eeeee5','#354b78'],'Danish roundel':['#a83e3d','#eeeee5','#a83e3d'],'Greek roundel':['#315b9b','#eeeee5','#315b9b'],'Spanish roundel':['#a83e3d','#e0b844','#a83e3d'],'Turkish roundel':['#a83e3d','#eeeee5','#a83e3d'],'Ukrainian roundel':['#355d9b','#d7b44b','#d7b44b']}[kind];rounds(cs)
    elif kind=='Polish checkerboard':
        d.rectangle((36,36,476,476),fill='#efeee9');d.rectangle((36,36,255,255),fill='#a63f42');d.rectangle((256,256,476,476),fill='#a63f42');d.rectangle((36,36,476,476),outline='#6a3434',width=4)
    elif kind=='Swiss cross':
        circle(220,'#a63f42');d.rectangle((211,105,301,407),fill='#efeee9');d.rectangle((105,211,407,301),fill='#efeee9')
    elif kind=='South Korean roundel':
        circle(220,'#eeeeea');d.pieslice((106,106,406,406),0,180,fill='#355b92');d.pieslice((106,106,406,406),180,360,fill='#a63f42');d.ellipse((106,181,256,331),fill='#a63f42');d.ellipse((256,181,406,331),fill='#355b92')
    elif kind=='Custom emblem':
        shape=spec.get('shape','Shield');symbol=spec.get('symbol','Star');motto=str(spec.get('motto',''))[:48]
        if shape=='Roundel':circle(230,fg);circle(208,bg)
        elif shape=='Diamond':d.polygon([(256,16),(496,256),(256,496),(16,256)],fill=fg);d.polygon([(256,45),(467,256),(256,467),(45,256)],fill=bg)
        else:d.polygon([(55,40),(457,40),(440,310),(365,410),(256,490),(147,410),(72,310)],fill=fg);d.polygon([(76,60),(436,60),(421,304),(351,392),(256,464),(161,392),(91,304)],fill=bg)
        if symbol=='Star':star(256,226,110,accent)
        elif symbol=='Compass':star(256,226,122,accent,8)
        elif symbol=='Wings':d.polygon([(91,151),(256,205),(421,151),(361,261),(282,282),(256,342),(230,282),(151,261)],fill=accent)
        elif symbol=='Lightning':d.polygon([(278,110),(169,247),(244,247),(221,340),(341,204),(267,204)],fill=accent)
        elif symbol=='Chevron':d.polygon([(126,172),(256,92),(386,172),(386,232),(256,152),(126,232)],fill=accent);d.polygon([(126,247),(256,167),(386,247),(386,307),(256,227),(126,307)],fill=accent)
        else:raise ValueError('Unknown emblem symbol')
        if text:label(text,367,54)
        if motto:label(motto,411,28)
    elif kind=='Japanese roundel':circle(220,'#f0efea');circle(198,'#a9403e')
    elif kind=='German cross':
        for w,c in [(156,'#efeee9'),(114,'#242728')]:d.rectangle((256-w//2,36,256+w//2,476),fill=c);d.rectangle((36,256-w//2,476,256+w//2),fill=c)
    elif kind=='Canadian maple':
        rounds(['#ab4441','#eeeae2','#eeeae2']);d.polygon([(256,92),(279,162),(310,144),(301,213),(360,188),(348,234),(383,250),(314,301),(328,329),(268,321),(268,403),(244,403),(244,321),(184,329),(198,301),(129,250),(164,234),(152,188),(211,213),(202,144),(233,162)],fill='#ab4441')
    elif kind=='Swedish crowns':
        circle(220,'#325e91')
        for x,y in [(178,177),(334,177),(256,331)]:d.polygon([(x-58,y-35),(x-35,y-5),(x,y-40),(x+35,y-5),(x+58,y-35),(x+42,y+37),(x-42,y+37)],fill='#d5b65b')
    elif kind=='Brazilian roundel':circle(220,'#39754b');star(256,256,205,'#d7bf65');circle(85,'#355d91');star(256,256,63,'#e9e9df')
    elif kind.endswith('shield') or kind.endswith('crest'):
        d.polygon([(56,58),(456,58),(445,305),(388,396),(256,480),(124,396),(67,305)],fill=fg);d.polygon([(75,78),(437,78),(425,299),(372,380),(256,455),(140,380),(87,299)],fill=bg)
        if kind in ['Solari crest','Compass shield']:star(256,226,140,accent,8);circle_r=45;d.ellipse((211,181,301,271),fill=fg)
        elif kind in ['Verdant crest','Falcon shield']:d.polygon([(95,155),(256,220),(417,155),(365,255),(282,278),(256,362),(230,278),(147,255)],fill=accent)
        elif kind=='Wolf shield':d.polygon([(146,130),(202,182),(256,160),(310,182),(366,130),(343,285),(256,365),(169,285)],fill=accent);d.polygon([(190,236),(235,248),(217,268)],fill=fg);d.polygon([(322,236),(277,248),(295,268)],fill=fg)
        else:d.polygon([(278,108),(172,260),(244,260),(216,372),(342,210),(268,210)],fill=accent)
        if text:label(text,405,38)
    elif kind in ['Shark mouth','Tiger teeth']:
        d.polygon([(18,172),(112,208),(256,232),(400,208),(494,172),(451,295),(360,342),(256,355),(152,342),(61,295)],fill=accent);d.polygon([(30,184),(116,224),(256,249),(396,224),(482,184),(442,280),(352,326),(256,339),(160,326),(70,280)],fill='#272727')
        for i in range(10):
            x=53+i*43; y=218+int(25*math.sin(i*math.pi/9));d.polygon([(x,y),(x+38,y+3),(x+21,y+52)],fill=fg);d.polygon([(x,y+77),(x+38,y+77),(x+18,y+43)],fill=fg)
    elif kind=='Rescue arrow':d.polygon([(20,185),(335,185),(335,112),(492,256),(335,400),(335,327),(20,327)],fill=fg);label(text or 'RESCUE',256,60,bg)
    elif kind in ['Danger intake','Ejection seat']:
        d.polygon([(256,35),(486,440),(26,440)],fill=accent);d.polygon([(256,75),(451,417),(61,417)],fill=bg);label('!',260,180);label(text or ('INTAKE' if kind=='Danger intake' else 'EJECTION'),472,43)
    else:label(text or {'No step':'NO STEP','Fuel':'FUEL','Ground here':'GROUND HERE','Tail code':'FF','Serial number':'06-4123','Custom text':'REBEL'}.get(kind,kind),256,115)
    if low:
        a=np.array(im);lum=a[:,:,:3].astype(float)@np.array([.2126,.7152,.0722]);base=np.array([int(fg[i:i+2],16) for i in (1,3,5)]);a[:,:,:3]=np.uint8(np.clip(base+(lum[:,:,None]-128)*.22,0,255));im=Image.fromarray(a)
    box=im.getbbox()
    return im.crop(box) if box else im

def vector(x,name):
    a=np.asarray(x,float)
    if a.shape!=(3,) or not np.isfinite(a).all():raise ValueError('Invalid decal '+name)
    return a

def project_decal(image, xyz, normals, spec, forward='+Z', checkpoint=None):
    p=vector(spec['point'],'point');n=vector(spec['normal'],'normal');right=vector(spec['right'],'right');n/=max(np.linalg.norm(n),1e-12);right-=n*np.dot(right,n);right/=max(np.linalg.norm(right),1e-12)
    if np.linalg.norm(n)<.9 or np.linalg.norm(right)<.9:raise ValueError('Invalid decal orientation')
    width=float(spec.get('width',.12));rotation=float(spec.get('rotation',0));depth=float(spec.get('depth',.025));opacity=float(spec.get('opacity',100))/100
    if not .002<=width<=1 or not .001<=depth<=.5 or not -360<=rotation<=360 or not 0<=opacity<=1:raise ValueError('Invalid decal size, angle, depth or opacity')
    im=np.asarray(image.convert('RGBA'));h,w=im.shape[:2];height=width*h/w;result=np.zeros(xyz.shape[:2]+(4,),np.uint8)
    axis=2 if forward.endswith('X') else 0;reflect=np.ones(3);reflect[axis]=-1
    for center,normal,r in [(p,n,right)]+([(p*reflect,n*reflect,-right*reflect)] if spec.get('mirror') else []):
        up=np.cross(normal,r);angle=math.radians(rotation);r,up=r*math.cos(angle)+up*math.sin(angle),up*math.cos(angle)-r*math.sin(angle)
        # Bound temporary projection arrays, and permit cooperative cancellation.
        for start in range(0,xyz.shape[0],128):
            if checkpoint:checkpoint()
            sl=slice(start,start+128);delta=xyz[sl]-center;tile=result[sl]
            u=delta@r/width+.5;v=.5-delta@up/height;z=delta@normal;valid=(u>=0)&(u<1)&(v>=0)&(v<1)&(np.abs(z)<=depth)&((normals[sl]@normal)>.20)
            sampled=im[np.clip((v*h).astype(int),0,h-1),np.clip((u*w).astype(int),0,w-1)].copy();sampled[:,:,3]=np.uint8(sampled[:,:,3]*valid*opacity+.5);replace=sampled[:,:,3]>tile[:,:,3];tile[replace]=sampled[replace]
    return Image.fromarray(result)

def weather(image,original,settings):
    """Cosmetic, texture-space approximation; no physical material claims."""
    a=np.array(image,dtype=np.float32);h,w=a.shape[:2];gray=original.convert('L').resize((w,h));o=np.asarray(gray,np.float32);rng=np.random.default_rng(int(settings.get('seed',42)));noise=rng.random((h,w));panel=np.abs(o-np.asarray(gray.filter(ImageFilter.GaussianBlur(2)),np.float32));
    for k in ('panel','chips','stain'):
        v=float(settings.get(k,0));
        if not 0<=v<=100:raise ValueError('Wear values must be 0–100')
    panel_weight=np.clip(panel/35,0,1)*float(settings.get('panel',0))/100;a[:,:,:3]*=1-.42*panel_weight[:,:,None]
    chip=(noise>1-float(settings.get('chips',0))*.0015)&(panel>6);a[:,:,:3][chip]=a[:,:,:3][chip]*.25+np.array([135,132,124])*.75
    y,x=np.ogrid[0:h,0:w];stain=np.exp(-((x/w-.5)/.18)**2)*np.clip((y/h-.45)*1.8,0,1)*float(settings.get('stain',0))/100;a[:,:,:3]*=1-.55*stain[:,:,None]
    # Additional optional wear controls, deterministic and alpha preserving.
    values={k:float(settings.get(k,0)) for k in ('fade','grime','scratches')}
    if not all(np.isfinite(v) and 0<=v<=100 for v in values.values()):raise ValueError('Wear values must be 0–100')
    rgb=a[:,:,:3]
    if values['fade']:
        f=values['fade']/100*.36;rgb[:]=rgb*(1-f)+(rgb.mean(2,keepdims=True)*.65+85)*f
    if values['grime']:
        cloud=Image.fromarray(np.uint8(rng.random((32,32))*255)).resize((w,h),Image.Resampling.BILINEAR)
        rgb[:]*=1-(np.asarray(cloud,dtype=np.float32)/255*values['grime']/100*.55)[:,:,None]
    if values['scratches']:
        lines=Image.new('L',(w,h));draw=ImageDraw.Draw(lines)
        for _ in range(int(values['scratches']*max(w,h)/512*2)):
            x0=int(rng.integers(w));y0=int(rng.integers(h));length=int(rng.integers(2,max(3,w//28)));draw.line((x0,y0,x0+length,y0+int(rng.integers(-2,3))),fill=int(rng.integers(45,170)),width=1)
        mix=np.asarray(lines,dtype=np.float32)[:,:,None]/255;rgb[:]=rgb*(1-mix)+170*mix
    return Image.fromarray(np.uint8(np.clip(a,0,255)))
