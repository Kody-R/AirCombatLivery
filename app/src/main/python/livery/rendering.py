"""Offline orthographic textured preview renderer. Static triangle geometry, approximate lighting.
No full PBR or transparent sorting; intended for asset thumbnails/contact sheets.
"""
import math, io
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from .advanced import Scene, accessor
from .engine import png

VIEWS={'three-quarter':(42,25),'front':(0,0),'rear':(180,0),'left':(-90,0),'right':(90,0),'top':(0,90),'bottom':(0,-90)}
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
            self.parts.append((self.scene.normalized(positions),ids,uv,tex,factor,mat,sampler))
    def render(self,view='three-quarter',size=320,forward='+Z',environment='transparent',photo=None,*,lighting=None,composition=None,checkpoint=None):
        if not 96<=size<=2048:raise ValueError('Render size must be 96–2048')
        if forward not in ('+X','-X','+Z','-Z'):raise ValueError('Invalid forward axis')
        az,el=VIEWS[view] if isinstance(view,str) else view
        a,e=np.deg2rad([az+{'+Z':0,'-Z':180,'+X':90,'-X':-90}[forward],el]);direction=np.array([np.sin(a)*np.cos(e),np.sin(e),np.cos(a)*np.cos(e)]);right=np.array([np.cos(a),0,-np.sin(a)]);up=np.cross(direction,right)
        lighting=lighting or {};composition=composition or {};checkpoint=checkpoint or (lambda:None)
        w=int(size);h=max(96,int(size*.75));scale=min(w,h)*.83*composition.get('zoom',1);pixels=np.zeros((h,w,4),np.uint8);depth=np.full((h,w),-np.inf,np.float32);light=np.array(lighting.get('direction',[-.35,.8,.48]),float);light/=np.linalg.norm(light)
        def wrap(x,mode):return np.clip(x,0,.999999) if mode==33071 else np.minimum(1-np.abs(x%2-1),.999999) if mode==33648 else x%1
        for pos,ids,uv,tex,factor,mat,sampler in self.parts:
            screen=np.column_stack((w*(.5+composition.get('x',0))+(pos@right)*scale,h*(.5+composition.get('y',0))-(pos@up)*scale,pos@direction));tri=screen[ids];lo=np.maximum(np.floor(tri[:,:,:2].min(1)).astype(int),0);hi=np.minimum(np.ceil(tri[:,:,:2].max(1)).astype(int),[w-1,h-1]);norm=np.cross(pos[ids[:,1]]-pos[ids[:,0]],pos[ids[:,2]]-pos[ids[:,0]]);norm/=np.maximum(np.linalg.norm(norm,axis=1)[:,None],1e-12);norm*=np.where(norm@direction<0,-1,1)[:,None];ambient=lighting.get('ambient',.46);shade=(ambient+(1-ambient)*np.maximum(0,norm@light))*lighting.get('exposure',1)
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
                rgba[:,:3]*=shade[i];alpha=rgba[:,3];keep=alpha>=255*mat.get('alphaCutoff',.5) if mat.get('alphaMode')=='MASK' else alpha>12 if mat.get('alphaMode')=='BLEND' else np.ones(len(alpha),bool);yy,xx=np.where(valid);yy=yy[keep];xx=xx[keep];rgba=rgba[keep];rgba[:,3]=255;pixels[sl][yy,xx]=np.uint8(np.clip(rgba,0,255));depth[sl][yy,xx]=z[yy,xx]
        im=Image.fromarray(pixels)
        if environment=='transparent':return im
        if environment=='photo':
            if photo is None:raise ValueError('Choose a background photo')
            from PIL import ImageOps
            bg=ImageOps.fit(photo.convert('RGBA'),(w,h))
        else:
            colors={'studio':((80,97,115),(27,36,45)),'hangar':((37,44,50),(90,94,92)),'runway':((142,160,175),(70,74,78)),'dusk':((94,90,112),(35,39,49))}
            if environment not in colors:raise ValueError('Unknown environment')
            a,b=colors[environment];arr=np.repeat(np.linspace(a,b,h,dtype=np.uint8)[:,None,:],w,axis=1);bg=Image.fromarray(arr).convert('RGBA');d=ImageDraw.Draw(bg)
            if environment in ('hangar','runway'):
                for i in range(-3,4):d.line((w/2,h*.56,w/2+i*w*.35,h),fill='#737c82',width=1)
                if environment=='hangar':
                    for x in range(0,w,max(1,w//6)):d.line((x,0,x,h*.56),fill='#545d65',width=3)
        bg.alpha_composite(im);return bg

def sheet(entries,title='Aircraft assets'):
    if not entries:raise ValueError('No aircraft to display')
    cols=min(4,len(entries));w=cols*320;h=52+math.ceil(len(entries)/cols)*260;im=Image.new('RGB',(w,h),'#17232e');d=ImageDraw.Draw(im);d.text((16,16),title,fill='white',font=ImageFont.load_default(size=20))
    for i,(name,thumb,detail) in enumerate(entries):
        x=(i%cols)*320;y=52+(i//cols)*260;d.rounded_rectangle((x+5,y+5,x+315,y+255),8,fill='#263644');a=thumb.convert('RGBA');a.thumbnail((300,204));im.paste(a,(x+(320-a.width)//2,y+8),a);d.text((x+14,y+218),name[:38],fill='white',font=ImageFont.load_default(size=15));d.text((x+14,y+238),detail[:48],fill='#b8c9d5',font=ImageFont.load_default(size=12))
    return im
