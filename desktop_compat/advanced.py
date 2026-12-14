"""Scene-space projection, UV rasterization and ordered non-destructive layers.
Static triangle geometry only; overlapping UVs are reported; explicit repacking is available in repack.py.
"""
import copy, io
from collections import defaultdict
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
from scipy.ndimage import distance_transform_edt
from .markings import artwork, project_decal, weather
from .engine import GLB, settings, generate, composite, encode, png

ZONES=['All','Upper','Lower','Left','Right','Nose','Rear','Center','Outer wings','Brush']
MODES=['UV','Top','Side','Front','Triplanar']

def accessor(glb,i):
    a=glb.doc['accessors'][i]; v=glb.doc['bufferViews'][a['bufferView']]
    if a.get('sparse') or v.get('extensions',{}).get('EXT_meshopt_compression'): raise ValueError('Sparse/compressed accessors unsupported for 3D painting')
    dt=np.dtype({5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]); n={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]; stride=v.get('byteStride',dt.itemsize*n); start=v.get('byteOffset',0)+a.get('byteOffset',0); count=a['count']
    if count<1 or stride<dt.itemsize*n or start+(count-1)*stride+n*dt.itemsize>v.get('byteOffset',0)+v['byteLength']: raise ValueError('Invalid accessor range')
    x=np.ndarray((count,n),dtype=dt,buffer=glb.binary,offset=start,strides=(stride,dt.itemsize)).copy()
    if a.get('normalized') and dt.kind in 'iu': x=np.maximum(-1,x.astype(np.float32)/np.iinfo(dt).max)
    return x

def matrix(n):
    if 'matrix' in n:return np.array(n['matrix'],float).reshape(4,4).T
    x,y,z,w=n.get('rotation',[0,0,0,1]); m=np.eye(4); m[:3,:3]=np.array([[1-2*y*y-2*z*z,2*x*y-2*z*w,2*x*z+2*y*w],[2*x*y+2*z*w,1-2*x*x-2*z*z,2*y*z-2*x*w],[2*x*z-2*y*w,2*y*z+2*x*w,1-2*x*x-2*y*y]])*np.array(n.get('scale',[1,1,1]));m[:3,3]=n.get('translation',[0,0,0]);return m

class Scene:
    def __init__(self,glb):
        self.glb=glb;self.parts=[];d=glb.doc;nodes=d.get('nodes',[])
        def walk(i,parent,stack):
            if i in stack:raise ValueError('Node cycle')
            n=nodes[i];m=parent@matrix(n)
            if 'mesh' in n:
                mi=n['mesh']
                for p in d['meshes'][mi]['primitives']:
                    if p.get('mode',4)!=4 or 'POSITION' not in p.get('attributes',{}):continue
                    if 'KHR_draco_mesh_compression' in p.get('extensions',{}):raise ValueError('Draco geometry unsupported')
                    pos=accessor(glb,p['attributes']['POSITION']).astype(float);pos=pos@m[:3,:3].T+m[:3,3];ids=accessor(glb,p['indices']).ravel().astype(int) if 'indices' in p else np.arange(len(pos));
                    if len(ids)%3 or np.any(ids<0) or np.any(ids>=len(pos)):raise ValueError('Invalid triangle indices')
                    self.parts.append((mi,p,pos,ids.reshape(-1,3)))
            for c in n.get('children',[]):walk(c,m,stack|{i})
        roots=d.get('scenes',[{'nodes':[i for i in range(len(nodes)) if not any(i in n.get('children',[]) for n in nodes)]}])[d.get('scene',0)].get('nodes',[])
        for i in roots:walk(i,np.eye(4),set())
        if not self.parts:raise ValueError('No static triangle geometry for projection')
        lo=np.min([p.min(axis=0) for _,_,p,_ in self.parts],axis=0);hi=np.max([p.max(axis=0) for _,_,p,_ in self.parts],axis=0);self.center=(lo+hi)/2;self.span=np.maximum(hi-lo,1e-9);self.unit=float(max(self.span));
        if not np.isfinite(self.unit):raise ValueError('Invalid scene bounds')
    def normalized(self,p):return (p-self.center)/self.unit
    def pick(self,origin,direction,mat,meshes,detail=False):
        o=np.asarray(origin,float);v=np.asarray(direction,float)
        if o.shape!=(3,) or v.shape!=(3,) or not np.isfinite(o).all() or not np.isfinite(v).all() or np.linalg.norm(v)<1e-10:raise ValueError('Invalid ray')
        v/=np.linalg.norm(v);best=float('inf');hit=None
        for mi,p,pos,ids in self.parts:
            if (self.glb.doc.get('materials',[])[p['material']] if 'material' in p else {}).get('alphaMode')=='BLEND' and not (mi in meshes and p.get('material')==mat):continue
            a,b,c=pos[ids].transpose(1,0,2);e=b-a;f=c-a;h=np.cross(v,f);det=np.einsum('ij,ij->i',e,h);valid=np.abs(det)>1e-12;inv=np.divide(1,det,out=np.zeros_like(det),where=valid);q=o-a;u=np.einsum('ij,ij->i',q,h)*inv;r=np.cross(q,e);w=r@v*inv;t=np.einsum('ij,ij->i',f,r)*inv;ok=valid&(u>=0)&(w>=0)&(u+w<=1)&(t>0)&(t<best)
            if ok.any():
                i=int(np.argmin(np.where(ok,t,np.inf)));best=float(t[i]);normal=np.cross(e[i],f[i]);normal/=max(np.linalg.norm(normal),1e-12);hit=(mi,p.get('material'),o+v*best,normal)
        if hit is None or hit[0] not in meshes or hit[1]!=mat:return None
        return {"point":self.normalized(hit[2]).tolist(),"normal":hit[3].tolist()} if detail else self.normalized(hit[2]).tolist()
    def raster(self,mat,meshes,size,padding=4,with_normals=False,checkpoint=None):
        w,h=size;coords=np.zeros((h,w,3),np.float32);covered=np.zeros((h,w),bool);conflict=np.zeros_like(covered);normals=np.zeros_like(coords) if with_normals else None;d=self.glb.doc;ti=d['materials'][mat].get('pbrMetallicRoughness',{}).get('baseColorTexture',{});ext=ti.get('extensions',{}).get('KHR_texture_transform',{});uvkey='TEXCOORD_'+str(ext.get('texCoord',ti.get('texCoord',0)));r=ext.get('rotation',0);rot=np.array([[np.cos(r),-np.sin(r)],[np.sin(r),np.cos(r)]]);triangles=0;outside=0
        for mi,p,pos,ids in self.parts:
            if mi not in meshes or p.get('material')!=mat:continue
            if uvkey not in p['attributes']:raise ValueError('Missing '+uvkey)
            uv=accessor(self.glb,p['attributes'][uvkey]).astype(float);uv=(uv*np.array(ext.get('scale',[1,1])))@rot.T+np.array(ext.get('offset',[0,0]));pos=self.normalized(pos)
            for ind in ids:
                if checkpoint and triangles%256==0:checkpoint()
                t=uv[ind];q=pos[ind];triangles+=1
                if not np.isfinite(t).all():raise ValueError('Invalid UV coordinates')
                if np.any(t < -1e-5) or np.any(t>1.00001):outside+=1
                a,b,c=t*np.array([w,h])-.5;lo=np.maximum(np.floor(np.minimum(np.minimum(a,b),c)).astype(int),0);hi=np.minimum(np.ceil(np.maximum(np.maximum(a,b),c)).astype(int),[w-1,h-1]);
                if np.any(hi<lo):continue
                den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1]);
                if abs(den)<1e-10:continue
                y,x=np.ogrid[lo[1]:hi[1]+1,lo[0]:hi[0]+1];u=((b[1]-c[1])*(x-c[0])+(c[0]-b[0])*(y-c[1]))/den;v=((c[1]-a[1])*(x-c[0])+(a[0]-c[0])*(y-c[1]))/den;z=1-u-v;inside=(u>=-1e-7)&(v>=-1e-7)&(z>=-1e-7)
                if not inside.any():continue
                sl=(slice(lo[1],hi[1]+1),slice(lo[0],hi[0]+1));old=covered[sl];dst=coords[sl];xyz=u[...,None]*q[0]+v[...,None]*q[1]+z[...,None]*q[2];over=inside&old;conflict[sl]|=over&(np.linalg.norm(dst-xyz,axis=2)>.002);new=inside&~old;dst[new]=xyz[new];
                if with_normals:
                    normal=np.cross(q[1]-q[0],q[2]-q[0]);normal/=max(np.linalg.norm(normal),1e-12);normals[sl][new]=normal
                old|=inside
        if not covered.any():raise ValueError('No rasterizable UV coverage for selected meshes')
        count=int(covered.sum());report={'triangles':triangles,'covered_texels':count,'overlap_texels':int(conflict.sum()),'out_of_range_triangles':outside}
        if outside:raise ValueError(f'{outside} triangles extend outside 0–1 UVs; use UV mode or unwrap/repack first')
        if checkpoint:checkpoint()
        if padding:
            dist,idx=distance_transform_edt(~covered,return_indices=True);pad=(dist<=padding)&~covered;coords[pad]=coords[idx[0][pad],idx[1][pad]];
            if with_normals:normals[pad]=normals[idx[0][pad],idx[1][pad]]
            covered|=pad
        return (coords,covered,report,normals) if with_normals else (coords,covered,report)

def orient(xyz,layer):
    axis=layer.get('forward','+Z')
    if axis not in ('+Z','-Z','+X','-X'):raise ValueError('Unknown forward axis')
    if axis=='+Z':return xyz
    if axis=='-Z':return xyz*np.array([-1,1,-1])
    return xyz[..., [2,1,0]]*np.array([-1,1,1] if axis=='+X' else [1,1,-1])

def zone_mask(scene,xyz,zone,layer):
    xyz=orient(xyz,layer);x,y,z=xyz.transpose(2,0,1);threshold=float(layer.get('split',0))/100
    if not -0.5<=threshold<=.5:raise ValueError('Split must be -50 to 50')
    if zone=='All':return np.ones(x.shape,np.float32)
    if zone=='Brush':
        result=np.zeros(x.shape,np.float32);strokes=layer.get('strokes',[])
        if len(strokes)>1000:raise ValueError('Too many brush dabs (max 1000)')
        for dab in strokes:
            p=np.asarray(dab['point'],float);r=float(dab['radius']);
            if p.shape!=(3,) or not np.isfinite(p).all() or not .001<=r<=.5:raise ValueError('Invalid brush dab')
            p=orient(p,layer)
            for point in [p,p*np.array([-1,1,1])] if layer.get('symmetry') else [p]:
                dist=np.linalg.norm(xyz-point,axis=2);weight=np.clip((1-dist/r)*3,0,1)*float(np.clip(dab.get('pressure',1),0,1));result=np.maximum(result,weight) if not dab.get('erase') else result*(1-weight)
        return result
    if zone=='Upper':return (y>=threshold).astype(float)
    if zone=='Lower':return (y<threshold).astype(float)
    if zone=='Left':return (x<threshold).astype(float)
    if zone=='Right':return (x>=threshold).astype(float)
    if zone=='Nose':return (z>=threshold).astype(float)
    if zone=='Rear':return (z<threshold).astype(float)
    if zone=='Center':return (abs(x)<=scene.span[2 if layer.get('forward','+Z').endswith('X') else 0]/scene.unit*.22).astype(float)
    if zone=='Outer wings':return (abs(x)>scene.span[2 if layer.get('forward','+Z').endswith('X') else 0]/scene.unit*.22).astype(float)
    raise ValueError('Unknown paint zone')

def project(pattern,xyz,mode,layer,normals=None):
    if mode=='Triplanar':
        if normals is None:raise ValueError('Triplanar needs surface normals')
        weight=np.abs(orient(normals,layer))**4;weight/=np.maximum(weight.sum(axis=2,keepdims=True),1e-9)
        out=sum(np.asarray(project(pattern,xyz,m,layer),np.float32)*weight[...,i,None] for i,m in enumerate(('Side','Top','Front')))
        return Image.fromarray(np.uint8(np.clip(out,0,255)))
    xyz=orient(xyz,layer);axes={'Top':(0,2),'Side':(2,1),'Front':(0,1)}[mode];stretch=float(layer.get('stretch',100))/100
    if not .25<=stretch<=4:raise ValueError('Stretch must be 25–400%')
    a=xyz[:,:,axes[0]];b=xyz[:,:,axes[1]]
    if layer.get('symmetry') and axes[0]==0:a=np.abs(a)
    u=np.clip(a/stretch+.5,0,0.999999) if stretch>=1 else (a/stretch+.5)%1;v=np.clip(.5-b,0,0.999999);im=np.asarray(pattern);h,w=im.shape[:2];return Image.fromarray(im[np.minimum((v*h).astype(int),h-1),np.minimum((u*w).astype(int),w-1)])

def original_image(glb,mat,s):
    p=glb.doc['materials'][mat].get('pbrMetallicRoughness',{});tex=p.get('baseColorTexture');factor=p.get('baseColorFactor',[1,1,1,1]);im=glb.image(glb.doc['textures'][tex['index']]['source']) if tex else Image.new('RGBA',(1024,1024),'white');
    if getattr(glb,'mobile_source',False) and s['resolution'] and max(im.size)>s['resolution']:
        im.thumbnail((s['resolution'],s['resolution']),Image.Resampling.LANCZOS)
    a=np.asarray(im,dtype=np.float32)/255;rgb=a[:,:,:3];lin=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)*np.asarray(factor[:3]);a[:,:,:3]=np.where(lin<=.0031308,lin*12.92,1.055*np.maximum(lin,0)**(1/2.4)-.055);a[:,:,3]*=factor[3];im=Image.fromarray(np.uint8(np.clip(a,0,1)*255+.5));size=im.size
    if s['resolution']:size=tuple(max(1,round(x*s['resolution']/max(size))) for x in size)
    if max(size)>8192:raise ValueError('Set output resolution to 8192 or lower')
    return im.resize(size,Image.Resampling.LANCZOS)

def bake(glb,layers,decode_image=lambda x:None,scene=None,progress=None):
    progress=progress or (lambda stage,percent:None)
    if not isinstance(layers,list) or not 1<=len(layers)<=32:raise ValueError('Use 1–32 paint layers')
    groups=defaultdict(list);validated=[]
    for layer in layers:
        if not layer.get('enabled',True) or layer.get('group_enabled') is False:continue
        mat=int(layer['material']);meshes=set(layer['meshes']);s=settings(layer['settings']);mode=layer.get('mode','UV');zone=layer.get('zone','All')
        if not 0<=mat<len(glb.doc.get('materials',[])) or not meshes or not meshes<={u['mesh'] for u in glb.usages(mat)} or mode not in MODES or zone not in ZONES:raise ValueError('Invalid layer target, mode or zone')
        i=len(validated);validated.append((layer,s));
        for mesh in meshes:groups[mat,mesh].append(i)
    if not groups:raise ValueError('Enable at least one paint layer')
    merged=defaultdict(list)
    for (mat,mesh),inds in groups.items():merged[mat,tuple(inds)].append(mesh)
    # Process smaller subsets first; original material remains until last subset.
    current=glb;reports=[];previews=[]
    total=sum(len(inds) for _,inds in merged);done=0
    for (mat,inds),meshes in merged.items():
        progress("Preparing material group",5+int(80*done/total))
        selected=[validated[i] for i in inds];last=selected[-1][1];finish=next((s['finish'] for _,s in reversed(selected) if s['finish']!='Original'),'Original');last={**last,'finish':finish};orig=original_image(glb,mat,last);size=orig.size;result=orig.copy();coords=coverage=normals=None;report={};decal_reports=[];material_edits=[];effect_edit=None;painted=False;pat=orig.convert('RGB');need_normals=any(l.get('mode')=='Triplanar' or l.get('decal') for l,_ in selected)
        for layer,s in selected:
            pct=5+int(80*done/total);progress('Baking '+str(layer.get('name','paint layer')),pct);done+=1
            if layer.get('specialEffect') is not None:
                from .effects import textures
                if s['opacity']<=0:continue
                if layer.get('mode','UV')!='UV' or layer.get('zone','All')!='All':raise ValueError('Effects require UV-space layers')
                auto=layer['specialEffect'].get('automotive');prepared=None
                if auto is not None:
                    from .automotive import full_maps,normalize as normalize_auto
                    auto=normalize_auto(auto);xyz=None
                    if auto['layout']!='None':
                        if scene is None:scene=Scene(glb)
                        if coords is None:
                            raster=scene.raster(mat,meshes,size,with_normals=need_normals,checkpoint=lambda:progress('Projecting automotive graphics',pct));coords,coverage,report=raster[:3];normals=raster[3] if need_normals else None
                        if report.get('overlap_texels',0)>max(16,report.get('covered_texels',1)*.02):raise ValueError('Automotive spatial graphics require non-overlapping UVs; repack or use a solid layout')
                        xyz=orient(coords,auto).astype(np.float32)
                        # Normalize each aircraft axis independently for consistent stripe widths.
                        span=scene.span/scene.unit
                        if auto['forward'].endswith('X'):span=span[[2,1,0]]
                        xyz/=np.maximum(span,1e-9)
                    all_maps=full_maps(size,auto,lambda:progress('Baking automotive paint tiles',pct),xyz);prepared=all_maps[:3];pat,em=prepared[0],all_maps[3]
                else:pat,em=textures(size,layer['specialEffect'],lambda:progress('Baking effect texture tiles',pct))
                colored=pat.convert('RGBA');colored.putalpha(result.getchannel('A'));result=Image.blend(result,colored,s['opacity']/100);painted=True;effect_edit=(layer['specialEffect'],em,s['opacity']/100,prepared);continue
            if layer.get('materialEdit') is not None:
                opts=layer['materialEdit'];material_edits.append(opts)
                if layer.get('imported') or layer.get('adjustment'):
                    replacement=decode_image(layer.get('imported'));colored=replacement.convert('RGBA').resize(size,Image.Resampling.LANCZOS) if replacement is not None else result.copy()
                    adj=layer.get('adjustment',{});vals=[float(adj.get(k,1)) for k in ('brightness','contrast','saturation')]
                    if not all(np.isfinite(v) and 0<=v<=3 for v in vals):raise ValueError('Invalid material adjustment')
                    for cls,val in zip((ImageEnhance.Brightness,ImageEnhance.Contrast,ImageEnhance.Color),vals):colored=cls(colored).enhance(val)
                    colored.putalpha(result.getchannel('A'));result=Image.blend(result,colored,s['opacity']/100);pat=result.convert('RGB');painted=True
                continue
            painted=True
            mode=layer.get('mode','UV');zone=layer.get('zone','All');spatial=mode!='UV' or zone!='All' or bool(layer.get('decal'))
            if spatial and max(size)>4096:raise ValueError('Spatial baking is limited to 4096; use UV mode for 8192')
            if spatial and coords is None:
                if scene is None:scene=Scene(glb)
                raster=scene.raster(mat,meshes,size,padding=1 if glb.doc.get('asset',{}).get('extras',{}).get('rebelRepack',{}).get('material')==mat else 4,with_normals=need_normals,checkpoint=lambda:progress("Rasterizing UV coverage",pct));coords,coverage,report=raster[:3];normals=raster[3] if need_normals else None
            if layer.get('wearOnly'):
                # Independent cosmetic overlay: operate on accumulated paint, never replace it.
                colored=weather(result,orig,{**layer.get('wear',{}),'seed':s['seed']})
                am=np.full((size[1],size[0]),s['opacity']*2.55,np.float32)
                if spatial:am*=coverage*zone_mask(scene,coords,zone,layer)
                mask=decode_image(layer.get('mask'))
                if mask is not None:am*=np.asarray(mask.convert('L').resize(size),np.float32)/255
                result=Image.composite(colored,result,Image.fromarray(np.uint8(np.clip(am,0,255)+.00001)));pat=colored.convert('RGB');continue
            if layer.get('adjustment'):
                adj=layer['adjustment']; vals=[float(adj.get(k,1)) for k in ('brightness','contrast','saturation')]
                if not all(np.isfinite(v) and 0<=v<=3 for v in vals):raise ValueError('Adjustment values must be 0–3')
                colored=result.convert('RGB')
                for cls,val in zip((ImageEnhance.Brightness,ImageEnhance.Contrast,ImageEnhance.Color),vals):colored=cls(colored).enhance(val)
                colored=colored.convert('RGBA');colored.putalpha(result.getchannel('A'));am=Image.new('L',size,round(s['opacity']*2.55));mask=decode_image(layer.get('mask'))
                if mask is not None:
                    mask=mask.convert('L').resize(size);am=mask.point(lambda v:round(v*s['opacity']/100))
                if spatial:
                    am=Image.fromarray(np.uint8(np.asarray(am,np.float32)*coverage*zone_mask(scene,coords,zone,layer)))
                result=Image.composite(colored,result,am);pat=colored.convert('RGB');continue
            if layer.get('decal'):
                decal=layer['decal'];im=decode_image(decal.get('image')) if decal.get('image') else artwork(decal['art']);pat=project_decal(im,coords,normals,decal,layer.get('forward','+Z'),checkpoint=lambda:progress('Projecting decal tiles',pct));alpha=np.asarray(pat.getchannel('A'),np.float32)*coverage
                mask=decode_image(layer.get('mask'))
                if mask is not None:alpha*=np.asarray(mask.convert('L').resize(size,Image.Resampling.LANCZOS),np.float32)/255
                decal_reports.append({'kind':decal.get('art',{}).get('kind','Imported'),'text':decal.get('art',{}).get('text',''),'painted_texels':int(np.count_nonzero(alpha>=1))});colored=pat.copy();colored.putalpha(result.getchannel('A'));result=Image.composite(colored,result,Image.fromarray(np.uint8(alpha)));continue
            imported=decode_image(layer.get('imported'));mask=decode_image(layer.get('mask'));pat=generate(size if mode=='UV' else (max(size),max(size)),s,imported)
            if mode!='UV':pat=project(pat,coords,mode,layer,normals)
            alpha=np.full((size[1],size[0]),s['opacity']/100,np.float32)
            if spatial:alpha*=coverage*zone_mask(scene,coords,zone,layer)
            if mask is not None:
                mask=mask.convert('L').resize(size,Image.Resampling.LANCZOS)
                if layer.get('mask_invert'):mask=ImageOps.invert(mask)
                feather=float(layer.get('mask_feather',0))
                if not 0<=feather<=100:raise ValueError('Mask feather must be 0–100')
                if feather:mask=mask.filter(ImageFilter.GaussianBlur(feather))
                alpha*=np.asarray(mask,np.float32)/255
            if s['protect_dark']:alpha*=np.clip((np.asarray(orig.convert('L'),np.float32)-25)/45,0,1)
            colored=composite(orig,pat,{**s,'opacity':100,'protect_dark':False});
            if layer.get('wear'):colored=weather(colored,orig,{**layer['wear'],'seed':s['seed']})
            result=Image.composite(colored,result,Image.fromarray(np.uint8(np.clip(alpha,0,1)*255+.5)))
        progress("Encoding material group",5+int(80*done/total))
        if painted or finish!='Original':
            out,t,p=current.paint(mat,last,meshes,prepared=(result,pat));current=GLB(out)
        else:t,p=png(result),png(pat)
        if effect_edit is not None:
            from .effects import attach
            pi=next(i for i,pr in enumerate(glb.doc['meshes'][meshes[0]]['primitives']) if pr.get('material')==mat)
            target=current.doc['meshes'][meshes[0]]['primitives'][pi]['material']
            progress('Encoding effect material and emissive map',5+int(80*done/total));out,_=attach(current,target,meshes,*effect_edit[:3],prepared=effect_edit[3],checkpoint=lambda:progress('Encoding workshop maps',5+int(80*done/total)));current=GLB(out)
        if material_edits:
            from .graphics import edit_material
            # The original primitive index is stable even when a prior paint operation cloned its material.
            pi=next(i for i,pr in enumerate(glb.doc['meshes'][meshes[0]]['primitives']) if pr.get('material')==mat)
            target=current.doc['meshes'][meshes[0]]['primitives'][pi]['material']
            opts={}
            for edit in material_edits:
                for key,value in edit.items():
                    if key in ('roughness','metallic'):opts.pop(key+'_image',None)
                    if key in ('roughness_image','metallic_image'):opts.pop(key.removesuffix('_image'),None)
                    opts[key]=value
            if opts:
                progress('Editing material maps',5+int(80*done/total));out,_=edit_material(current,target,meshes,{**opts,'resolution':last['resolution']},decode_image);current=GLB(out)
        reports.append({'material':mat,'meshes':meshes,**report,**({'decals':decal_reports} if decal_reports else {})});previews.append((t,p))
    d=copy.deepcopy(current.doc);d['asset'].setdefault('extras',{})['rebelLivery']={'version':'1.0.0','modified':'Layered camouflage and markings','groups':reports,'layer_count':len(validated)}
    return encode(d,current.binary,current.other),previews,reports
