"""Offline orthographic textured preview renderer. Static triangle geometry, approximate lighting.
No full PBR or transparent sorting; intended for asset thumbnails/contact sheets.
"""
import math, io
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from .advanced import Scene, accessor
from .engine import png

VIEWS={'three-quarter':(42,25),'front':(0,0),'rear':(180,0),'left':(-90,0),'right':(90,0),'top':(0,90),'bottom':(0,-90)}
def studio_radiance(d,roughness,environment='studio',rotation=0):
    """Analytic broad sky and three HDR light lobes; no external HDRI assets."""
    d=np.asarray(d,dtype=np.float32);r=float(np.clip(roughness,0,1));a=math.radians(rotation);c=math.cos(a);s=math.sin(a)
    d=d@np.array([[c,0,s],[0,1,0],[-s,0,c]],np.float32)
    sky,floor,power={
        'studio':((.42,.53,.69),(.07,.09,.12),1.),'runway':((.65,.85,1.25),(.24,.20,.15),.9),
        'hangar':((.18,.23,.30),(.09,.075,.06),1.2),'dusk':((.18,.25,.52),(.055,.035,.035),1.4),
        'auto-showroom':((.78,.82,.88),(.22,.22,.24),1.5),'garage':((.28,.24,.20),(.13,.10,.08),1.2),'showroom':((.72,.75,.78),(.28,.28,.28),.75),'reflection':((.035,.045,.07),(.012,.012,.012),1.7)
    }.get(environment,((.42,.53,.69),(.07,.09,.12),1.))
    y=np.clip((d[...,1]+.25)/.8,0,1);y=y*y*(3-2*y);out=np.asarray(floor)+(np.asarray(sky)-floor)*y[...,None]
    width=105*(1-r*r)+2*r*r;amp=(1-r)**.7*.85+.15
    for axis,col,k in [((-.62,.72,.3),(4.8,1.65,.55) if environment=='dusk' else (4.2,3.8,3.3),.28),((.7,.28,-.6),(.35,2.6,5.2) if environment=='reflection' else (2,2.8,4.4),.7),((.05,.98,.13),(2.8,2.8,2.8),.16)]:
        axis=np.asarray(axis);axis=axis/np.linalg.norm(axis);out+=power*amp*np.maximum(d@axis,0)[...,None]**(width*k)*np.asarray(col)
    return out

def studio_surface(norm,direction,mat,environment,rotation=0):
    """Triangle-level reflection tint and coating, deliberately not per-pixel PBR."""
    pb=mat.get('pbrMetallicRoughness',{});ext=mat.get('extensions',{});metal=float(np.clip(pb.get('metallicFactor',1),0,1));rough=float(np.clip(pb.get('roughnessFactor',1),.045,1));facing=np.clip(norm@direction,0,1);ref=2*facing[:,None]*norm-direction
    env=studio_radiance(ref,rough,environment,rotation);diff=studio_radiance(norm,1,environment,rotation);f=.04+.96*(1-facing)**5
    coat=float(ext.get('KHR_materials_clearcoat',{}).get('clearcoatFactor',0));cr=float(ext.get('KHR_materials_clearcoat',{}).get('clearcoatRoughnessFactor',0));iri=float(ext.get('KHR_materials_iridescence',{}).get('iridescenceFactor',0));hue=.5+.5*np.cos(2*np.pi*(np.array([0,.33,.67])+facing[:,None]*1.45))
    tint=(1-metal)*diff*.46+metal*env*.85;add=(1-metal)*env*f[:,None]*.35+coat*studio_radiance(ref,max(.04,cr),environment,rotation)*.08+iri*hue*(1-facing[:,None])*.2
    auto=mat.get('extras',{}).get('rebelAutomotive')
    if auto:
        from .effects import rgb
        metal=float(auto['metallic']);rough=float(auto['roughness']);env=studio_radiance(ref,rough,environment,rotation);tint=(1-metal)*diff*.46+metal*env*.85
        shift=np.asarray([rgb(c)/255 for c in auto['shiftColors']]);t=(1-facing)*(len(shift)-1);i=np.minimum(t.astype(int),len(shift)-2);hue=shift[i]*(1-(t-i)[:,None])+shift[i+1]*(t-i)[:,None];weight=auto['shift']*(1-facing[:,None])*.65*auto.get('opacity',1);tint*=1-weight;add+=hue*weight*.65
        add+=rgb(auto['pearlColor'])/255*auto['pearl']*(1-facing[:,None])*.18
    return tint,add

class Preview:
    def __init__(self,glb,texture_cap=2048):
        self.scene=Scene(glb);self.parts=[];d=glb.doc;images={}
        for _,p,positions,ids in self.scene.parts:
            mat=d.get('materials',[])[p['material']] if 'material' in p else {};pb=mat.get('pbrMetallicRoughness',{});ti=pb.get('baseColorTexture',{});uv=None;tex=None;sampler={};factor=np.array(pb.get('baseColorFactor',[1,1,1,1]),float);factor[:3]=np.where(factor[:3]<=.0031308,12.92*factor[:3],1.055*factor[:3]**(1/2.4)-.055)
            ext=ti.get('extensions',{}).get('KHR_texture_transform',{});key='TEXCOORD_'+str(ext.get('texCoord',ti.get('texCoord',0)))
            if ti and key in p['attributes']:
                t=d['textures'][ti['index']];idx=t.get('source');sampler=d.get('samplers',[])[t['sampler']] if 'sampler' in t else {}
                if idx is not None:
                    if idx not in images:
                        im=glb.image(idx);im.thumbnail((texture_cap,texture_cap));images[idx]=np.asarray(im)
                    tex=images[idx];uv=accessor(glb,p['attributes'][key]).astype(float);angle=ext.get('rotation',0);uv=(uv*np.array(ext.get('scale',[1,1])))@np.array([[math.cos(angle),math.sin(angle)],[-math.sin(angle),math.cos(angle)]])+np.array(ext.get('offset',[0,0]))
            # Generated effect emission shares the baked base UV transform. Other imported
            # emissive maps may use a different UV set: leave those to the GLB viewer.
            emission=None;ei=mat.get('emissiveTexture');ef=np.array(mat.get('emissiveFactor',[0,0,0]),np.float32);strength=float(mat.get('extensions',{}).get('KHR_materials_emissive_strength',{}).get('emissiveStrength',1))
            if ei and uv is not None and {k:v for k,v in ei.items() if k!='index'}=={k:v for k,v in ti.items() if k!='index'}:
                et=d['textures'][ei['index']];idx=et.get('source')
                if idx is not None:
                    if idx not in images:
                        im=glb.image(idx);im.thumbnail((texture_cap,texture_cap));images[idx]=np.asarray(im)
                    emission=images[idx]
            self.parts.append((self.scene.normalized(positions),ids,uv,tex,factor,mat,sampler,emission,ef,strength))
    def render(self,view='three-quarter',size=320,forward='+Z',environment='transparent',photo=None,*,lighting=None,composition=None,checkpoint=None):
        if not 96<=size<=2048:raise ValueError('Render size must be 96–2048')
        if forward not in ('+X','-X','+Z','-Z'):raise ValueError('Invalid forward axis')
        az,el=VIEWS[view] if isinstance(view,str) else view
        a,e=np.deg2rad([az+{'+Z':0,'-Z':180,'+X':90,'-X':-90}[forward],el]);direction=np.array([np.sin(a)*np.cos(e),np.sin(e),np.cos(a)*np.cos(e)]);right=np.array([np.cos(a),0,-np.sin(a)]);up=np.cross(direction,right)
        lighting=lighting or {};composition=composition or {};checkpoint=checkpoint or (lambda:None)
        w=int(size);h=max(96,int(size*.75));scale=min(w,h)*.83*composition.get('zoom',1);pixels=np.zeros((h,w,4),np.uint8);depth=np.full((h,w),-np.inf,np.float32);light=np.array(lighting.get('direction',[-.35,.8,.48]),float);light/=np.linalg.norm(light)
        def wrap(x,mode):return np.clip(x,0,.999999) if mode==33071 else np.minimum(1-np.abs(x%2-1),.999999) if mode==33648 else x%1
        for pos,ids,uv,tex,factor,mat,sampler,emission,ef,strength in self.parts:
            screen=np.column_stack((w*(.5+composition.get('x',0))+(pos@right)*scale,h*(.5+composition.get('y',0))-(pos@up)*scale,pos@direction));tri=screen[ids];lo=np.maximum(np.floor(tri[:,:,:2].min(1)).astype(int),0);hi=np.minimum(np.ceil(tri[:,:,:2].max(1)).astype(int),[w-1,h-1]);norm=np.cross(pos[ids[:,1]]-pos[ids[:,0]],pos[ids[:,2]]-pos[ids[:,0]]);norm/=np.maximum(np.linalg.norm(norm,axis=1)[:,None],1e-12);norm*=np.where(norm@direction<0,-1,1)[:,None];ambient=lighting.get('ambient',.46);shade=(ambient+(1-ambient)*np.maximum(0,norm@light))*lighting.get('exposure',1)
            enhanced=bool(lighting.get('studioLighting',False));env_strength=lighting.get('reflectionStrength',.8)
            if enhanced:tint,reflection=studio_surface(norm,direction,mat,environment,lighting.get('environmentRotation',0))
            checkpoint()
            for step,i in enumerate(np.flatnonzero(np.all(hi>=lo,axis=1))):
                if step%128==0:checkpoint()
                a,b,c=tri[i];den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1]);
                if abs(den)<1e-8:continue
                x0,y0=lo[i];x1,y1=hi[i];y,x=np.ogrid[y0:y1+1,x0:x1+1];u=((b[1]-c[1])*(x+.5-c[0])+(c[0]-b[0])*(y+.5-c[1]))/den;v=((c[1]-a[1])*(x+.5-c[0])+(a[0]-c[0])*(y+.5-c[1]))/den;t=1-u-v;z=u*a[2]+v*b[2]+t*c[2];sl=(slice(y0,y1+1),slice(x0,x1+1));valid=(u>=-1e-6)&(v>=-1e-6)&(t>=-1e-6)&(z>depth[sl]);
                if not valid.any():continue
                if tex is not None:
                    q=uv[ids[i]];p=u[valid][:,None]*q[0]+v[valid][:,None]*q[1]+t[valid][:,None]*q[2];rgba=tex[(wrap(p[:,1],sampler.get('wrapT',10497))*tex.shape[0]).astype(int),(wrap(p[:,0],sampler.get('wrapS',10497))*tex.shape[1]).astype(int)].astype(float)*factor
                else:rgba=np.tile(255*factor,(int(valid.sum()),1))
                if enhanced:
                    linear=np.clip(rgba[:,:3]/255,0,1)**2.2;direct=(ambient*.28+(1-ambient)*max(0,float(norm[i]@light))*.68)
                    rgb=linear*(direct+(1-env_strength)*ambient+env_strength*tint[i])+reflection[i]*env_strength
                    if emission is not None and tex is not None:
                        epx=emission[(wrap(p[:,1],sampler.get('wrapT',10497))*emission.shape[0]).astype(int),(wrap(p[:,0],sampler.get('wrapS',10497))*emission.shape[1]).astype(int),:3];rgb+=(epx/255.)**2.2*ef*min(4,strength)
                    elif not mat.get('emissiveTexture'):rgb+=ef*min(4,strength)
                    rgb=np.maximum(rgb*lighting.get('exposure',1),0);rgba[:,:3]=255*np.clip(rgb/(1+rgb),0,1)**(1/2.2)
                else:rgba[:,:3]*=shade[i]
                if not enhanced and emission is not None and tex is not None:
                    epx=emission[(wrap(p[:,1],sampler.get('wrapT',10497))*emission.shape[0]).astype(int),(wrap(p[:,0],sampler.get('wrapS',10497))*emission.shape[1]).astype(int),:3];rgba[:,:3]+=epx*ef*min(4,strength)*.6
                # Analytic studio reflection tint only for generated effect materials.
                if not enhanced and 'rebelSpecialEffect' in mat.get('extras',{}):
                    pb=mat.get('pbrMetallicRoughness',{});ext=mat.get('extensions',{});metal=pb.get('metallicFactor',0);rough=pb.get('roughnessFactor',1);iri=ext.get('KHR_materials_iridescence',{}).get('iridescenceFactor',0);coat=ext.get('KHR_materials_clearcoat',{}).get('clearcoatFactor',0);facing=max(0,float(norm[i]@direction));reflection=max(0.,float(norm[i]@light))**max(2,12*(1-rough));rgba[:,:3]+=rgba[:,:3]*(metal*.28*reflection)+coat*reflection*28+iri*(1-facing)*np.array([45,17,70])
                alpha=rgba[:,3];keep=alpha>=255*mat.get('alphaCutoff',.5) if mat.get('alphaMode')=='MASK' else alpha>12 if mat.get('alphaMode')=='BLEND' else np.ones(len(alpha),bool);yy,xx=np.where(valid);yy=yy[keep];xx=xx[keep];rgba=rgba[keep];rgba[:,3]=255;pixels[sl][yy,xx]=np.uint8(np.clip(rgba,0,255));depth[sl][yy,xx]=z[yy,xx]
        im=Image.fromarray(pixels)
        if environment=='transparent':return im
        if environment=='photo':
            if photo is None:raise ValueError('Choose a background photo')
            from PIL import ImageOps
            bg=ImageOps.fit(photo.convert('RGBA'),(w,h))
        else:
            colors={'studio':((80,97,115),(27,36,45)),'hangar':((37,44,50),(90,94,92)),'runway':((142,160,175),(70,74,78)),'dusk':((94,90,112),(35,39,49)),'auto-showroom':((145,151,163),(29,32,38)),'garage':((65,54,45),(30,27,25)),'showroom':((105,106,114),(26,27,34)),'reflection':((17,24,37),(5,9,15))}
            if environment not in colors:raise ValueError('Unknown environment')
            a,b=colors[environment];arr=np.repeat(np.linspace(a,b,h,dtype=np.uint8)[:,None,:],w,axis=1);bg=Image.fromarray(arr).convert('RGBA');d=ImageDraw.Draw(bg)
            if environment in ('showroom','reflection','auto-showroom'):
                for x in (w*.15,w*.85):d.rounded_rectangle((int(x-w*.026),h//12,int(x+w*.026),int(h*.54)),radius=max(2,w//60),fill='#a8b2c6' if environment=='showroom' else '#3c5778')
                d.line((0,int(h*.82),w,int(h*.82)),fill='#727d8d' if environment=='showroom' else '#25354e',width=max(1,w//300))
            if environment in ('hangar','runway','garage'):
                for i in range(-3,4):d.line((w/2,h*.56,w/2+i*w*.35,h),fill='#737c82',width=1)
                if environment in ('hangar','garage'):
                    for x in range(0,w,max(1,w//6)):d.line((x,0,x,h*.56),fill='#545d65',width=3)
        bg.alpha_composite(im)
        # Optional photographic highlight glow. Preserve transparent PNG alpha exactly;
        # the glow is a stylistic postprocess only for composited backgrounds.
        glow=lighting.get('photoBloom',0)
        if glow>0:
            from PIL import ImageChops
            small=im.copy();small.thumbnail((512,512));rgb=small.convert('RGB');alpha=small.getchannel('A');lut=[int(max(0,(v-170)/85)*255*glow) for v in range(256)];bright=ImageChops.multiply(rgb.point(lut*3),Image.merge('RGB',(alpha,alpha,alpha)))
            halo=bright.filter(ImageFilter.GaussianBlur(max(1,small.width/85))).resize((w,h),Image.Resampling.BILINEAR);bg=ImageChops.screen(bg.convert('RGB'),halo).convert('RGBA')
        checkpoint();return bg

def sheet(entries,title='Aircraft assets'):
    if not entries:raise ValueError('No aircraft to display')
    cols=min(4,len(entries));w=cols*320;h=52+math.ceil(len(entries)/cols)*260;im=Image.new('RGB',(w,h),'#17232e');d=ImageDraw.Draw(im);d.text((16,16),title,fill='white',font=ImageFont.load_default(size=20))
    for i,(name,thumb,detail) in enumerate(entries):
        x=(i%cols)*320;y=52+(i//cols)*260;d.rounded_rectangle((x+5,y+5,x+315,y+255),8,fill='#263644');a=thumb.convert('RGBA');a.thumbnail((300,204));im.paste(a,(x+(320-a.width)//2,y+8),a);d.text((x+14,y+218),name[:38],fill='white',font=ImageFont.load_default(size=15));d.text((x+14,y+238),detail[:48],fill='#b8c9d5',font=ImageFont.load_default(size=12))
    return im
