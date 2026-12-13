"""Explicit static triangle atlas: unique base-color UVs; original UV sets retained.
Tradeoff: equal-sized per-triangle cells, not an optimized island unwrap.
"""
import copy, math
import numpy as np
from PIL import Image
from .engine import GLB,encode,png
from .advanced import accessor

def repack(glb,mat,meshes,resolution=2048):
    d=copy.deepcopy(glb.doc);chosen=set(meshes);valid={u['mesh'] for u in glb.usages(mat)}
    if not chosen or not chosen<=valid or resolution not in (512,1024,2048,4096):raise ValueError('Invalid repack selection or resolution')
    if any(n.get('mesh') in chosen and 'skin' in n for n in d.get('nodes',[])):raise ValueError('Repacking skinned meshes is not supported')
    targets=[]
    for mi in sorted(chosen):
        for p in d['meshes'][mi]['primitives']:
            if p.get('material')!=mat:continue
            if p.get('mode',4)!=4 or p.get('targets') or p.get('extensions'):raise ValueError('Repack supports static, uncompressed triangle primitives only')
            if sum(n.get('mesh')==mi for n in d.get('nodes',[]))>1:raise ValueError('Repack requires unique mesh instances')
            a=p['attributes'];count=d['accessors'][a['POSITION']]['count'];ids=accessor(glb,p['indices']).ravel().astype(int) if 'indices' in p else np.arange(count)
            if len(ids)%3 or np.any(ids<0) or np.any(ids>=count):raise ValueError('Invalid indices')
            targets.append((p,ids))
    total=sum(len(ids)//3 for _,ids in targets);cols=math.ceil(math.sqrt(total));cell=resolution//cols
    if cell<5:raise ValueError('Atlas cells too small; choose higher resolution or fewer meshes')
    # Preserve original normal/metallic/occlusion UVs and material attributes.
    material=copy.deepcopy(d['materials'][mat]);pb=material.setdefault('pbrMetallicRoughness',{});ti=pb.get('baseColorTexture',{});ext=ti.get('extensions',{}).get('KHR_texture_transform',{});key='TEXCOORD_'+str(ext.get('texCoord',ti.get('texCoord',0)));angle=ext.get('rotation',0);rot=np.array([[np.cos(angle),-np.sin(angle)],[np.sin(angle),np.cos(angle)]])
    if ti:
        tex=d['textures'][ti['index']];src=np.asarray(glb.image(tex['source']));sampler=d.get('samplers',[])[tex['sampler']] if 'sampler' in tex else {};wraps=[sampler.get('wrapS',10497),sampler.get('wrapT',10497)]
    else:src=np.full((1,1,4),255,np.uint8);wraps=[10497,10497]
    def wrap(x,mode):return np.clip(x,0,.999999) if mode==33071 else (1-np.abs(x%2-1)).clip(0,.999999) if mode==33648 else x%1
    binary=bytearray(glb.binary)
    def add(data,target=None):
        binary.extend(b'\0'*(-len(binary)%4));offset=len(binary);binary.extend(data);v={'buffer':0,'byteOffset':offset,'byteLength':len(data)}
        if target:v['target']=target
        d['bufferViews'].append(v);return len(d['bufferViews'])-1
    def attr(arr,typ,component=5126,normalized=False,position=False):
        arr=np.ascontiguousarray(arr);a={'bufferView':add(arr.tobytes(),34962),'componentType':component,'count':len(arr),'type':typ}
        if normalized:a['normalized']=True
        if position:a.update(min=arr.min(0).tolist(),max=arr.max(0).tolist())
        d['accessors'].append(a);return len(d['accessors'])-1
    uv_index=max([int(k.split('_')[1]) for p,_ in targets for k in p['attributes'] if k.startswith('TEXCOORD_')]+[-1])+1
    atlas=np.zeros((resolution,resolution,4),np.uint8);yy,xx=np.mgrid[:cell,:cell].astype(float);u=np.clip((xx-1)/(cell-3),0,1);v=np.clip((yy-1)/(cell-3),0,1);den=np.maximum(1,u+v);u/=den;v/=den
    idx=0;newmat=len(d['materials']);d['materials'].append(material)
    for p,ids in targets:
        attrs=p['attributes'];old=accessor(glb,attrs[key]) if key in attrs else np.zeros((d['accessors'][attrs['POSITION']]['count'],2));old=(old*np.asarray(ext.get('scale',[1,1])))@rot.T+np.asarray(ext.get('offset',[0,0]));uv=np.empty((len(ids),2),np.float32)
        for j,tri in enumerate(ids.reshape(-1,3)):
            x=(idx%cols)*cell;y=(idx//cols)*cell;idx+=1;uv[j*3:j*3+3]=np.array([[x+1.5,y+1.5],[x+cell-1.5,y+1.5],[x+1.5,y+cell-1.5]])/resolution
            a,b,c=old[tri];q=a+u[...,None]*(b-a)+v[...,None]*(c-a);sx=wrap(q[...,0],wraps[0])*src.shape[1]-.5;sy=wrap(q[...,1],wraps[1])*src.shape[0]-.5
            ix=np.floor(sx).astype(int);iy=np.floor(sy).astype(int);fx=(sx-ix)[...,None];fy=(sy-iy)[...,None]
            def bound(i,n,mode):return i%n if mode==10497 else np.clip(i,0,n-1)
            x0=bound(ix,src.shape[1],wraps[0]);x1=bound(ix+1,src.shape[1],wraps[0]);y0=bound(iy,src.shape[0],wraps[1]);y1=bound(iy+1,src.shape[0],wraps[1]);atlas[y:y+cell,x:x+cell]=np.uint8(np.clip((src[y0,x0]*(1-fx)+src[y0,x1]*fx)*(1-fy)+(src[y1,x0]*(1-fx)+src[y1,x1]*fx)*fy+.5,0,255))
        new={}
        for k,ai in attrs.items():
            olda=d['accessors'][ai];arr=accessor(glb,ai)[ids];ct=olda['componentType'];norm=olda.get('normalized',False)
            if norm:arr=arr.astype('<f4');ct=5126;norm=False
            new[k]=attr(arr,olda['type'],ct,norm,k=='POSITION')
        new['TEXCOORD_'+str(uv_index)]=attr(uv,'VEC2');p['attributes']=new;p.pop('indices',None);p['material']=newmat
    images=d.setdefault('images',[]);images.append({'bufferView':add(png(Image.fromarray(atlas))),'mimeType':'image/png','name':'Rebel unique triangle atlas'});samplers=d.setdefault('samplers',[]);samplers.append({'wrapS':33071,'wrapT':33071,'minFilter':9729,'magFilter':9729});textures=d.setdefault('textures',[]);textures.append({'source':len(images)-1,'sampler':len(samplers)-1});pb['baseColorTexture']={'index':len(textures)-1,'texCoord':uv_index};material['name']=material.get('name','Material')+' · Unique UV';d['buffers'][0]['byteLength']=len(binary);report={'triangles':total,'cell_pixels':cell,'resolution':resolution,'material':newmat,'meshes':sorted(chosen),'method':'triangle atlas'};d['asset'].setdefault('extras',{})['rebelRepack']=report
    return encode(d,bytes(binary),glb.other),report
