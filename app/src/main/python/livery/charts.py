"""Repack existing connected UV charts into a new unique base-color atlas.
Does not unwrap geometry: overlapping faces within a chart trigger the legacy fallback.
"""
import copy, math
import numpy as np
from PIL import Image
from .advanced import accessor,Scene
from .engine import GLB,encode,png
from .repack import repack as triangle_repack

def chart_groups(pos,uv,ids):
    parent=list(range(len(ids)));edges={}
    def find(i):
        while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
        return i
    def union(a,b):
        a,b=find(a),find(b)
        if a!=b:parent[b]=a
    # Include position to separate physically disconnected charts sharing UVs.
    verts=[tuple(x) for x in np.round(np.column_stack((pos,uv)),6)]
    for i,t in enumerate(ids):
        for a,b in ((t[0],t[1]),(t[1],t[2]),(t[2],t[0])):
            e=tuple(sorted((verts[a],verts[b])))
            if e in edges:union(i,edges[e])
            else:edges[e]=i
    groups={}
    for i in range(len(ids)):groups.setdefault(find(i),[]).append(i)
    return list(groups.values())

def pack(rects,res,pad=3):
    # Shelf packing, proportional original UV scale with minimum chart dimension.
    def attempt(scale):
        boxes=[(max(2,int(math.ceil(w*scale)))+2*pad,max(2,int(math.ceil(h*scale)))+2*pad,i) for i,(w,h) in enumerate(rects)];boxes.sort(key=lambda b:(-b[1],-b[0],b[2]));out=[None]*len(boxes);x=y=row=0
        for w,h,i in boxes:
            if w>res or h>res:return None
            if x+w>res:y+=row;x=0;row=0
            if y+h>res:return None
            out[i]=(x,y,w,h);x+=w;row=max(row,h)
        return out
    best=attempt(0)
    if best is None:raise ValueError('Too many UV charts for atlas')
    lo=0.;hi=res/max(max(w,h) for w,h in rects)*2
    for _ in range(22):
        mid=(lo+hi)/2;out=attempt(mid)
        if out is not None:lo=mid;best=out
        else:hi=mid
    return best

def chart_repack(glb,mat,meshes,resolution=2048,fallback=True):
    try:return _chart_repack(glb,mat,meshes,resolution)
    except ValueError as e:
        if not fallback:raise
        data,r=triangle_repack(glb,mat,meshes,resolution);r={**r,'chart_fallback':str(e)};g=GLB(data);g.doc['asset']['extras']['rebelRepack']=r;return encode(g.doc,g.binary,g.other),r

def _chart_repack(glb,mat,meshes,res):
    d=copy.deepcopy(glb.doc);chosen=set(meshes);valid={u['mesh'] for u in glb.usages(mat)}
    if not chosen or not chosen<=valid or res not in (512,1024,2048,4096):raise ValueError('Invalid repack target')
    if any(n.get('mesh') in chosen and 'skin' in n for n in d.get('nodes',[])):raise ValueError('Skinned mesh unsupported')
    material=copy.deepcopy(d['materials'][mat]);pb=material.setdefault('pbrMetallicRoughness',{});ti=pb.get('baseColorTexture',{});ext=ti.get('extensions',{}).get('KHR_texture_transform',{});key='TEXCOORD_'+str(ext.get('texCoord',ti.get('texCoord',0)));ang=ext.get('rotation',0);rot=np.array([[np.cos(ang),-np.sin(ang)],[np.sin(ang),np.cos(ang)]])
    if ti:
        t=d['textures'][ti['index']];src=np.asarray(glb.image(t['source']));sampler=d.get('samplers',[])[t['sampler']] if 'sampler' in t else {};wraps=[sampler.get('wrapS',10497),sampler.get('wrapT',10497)]
    else:src=np.full((1,1,4),255,np.uint8);wraps=[10497,10497]
    targets=[];charts=[]
    for mi in sorted(chosen):
        if sum(n.get('mesh')==mi for n in d.get('nodes',[]))>1:raise ValueError('Chart repacking requires unique mesh instances')
        for p in d['meshes'][mi]['primitives']:
            if p.get('material')!=mat:continue
            if p.get('mode',4)!=4 or p.get('targets') or p.get('extensions'):raise ValueError('Static uncompressed triangles only')
            a=p['attributes'];pos=accessor(glb,a['POSITION']);ids=accessor(glb,p['indices']).ravel().astype(int) if 'indices' in p else np.arange(len(pos));ids=ids.reshape(-1,3)
            if key not in a:raise ValueError('Existing UVs required for chart packing')
            uv=(accessor(glb,a[key]).astype(float)*np.asarray(ext.get('scale',[1,1])))@rot.T+np.asarray(ext.get('offset',[0,0]));
            if not np.isfinite(uv).all() or np.any(uv<-1e-5) or np.any(uv>1.00001):raise ValueError('Existing UVs must be within 0–1 for chart packing')
            target=(p,ids,uv,np.empty((len(ids),3,2),np.float32));targets.append(target)
            for group in chart_groups(pos,uv,ids):
                q=uv[ids[group]];lo=q.min((0,1));hi=q.max((0,1));span=hi-lo
                if np.any(span<1e-8):raise ValueError('Degenerate UV chart')
                tri=pos[ids[group]]; area=float(np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1).sum()/2); weight=np.sqrt(max(area,1e-12)/max(float(np.prod(span)),1e-12)); charts.append((target,group,lo,span,weight))
    if not charts:raise ValueError('No charts')
    boxes=pack([tuple(c[3]*c[4]) for c in charts],res);atlas=np.zeros((res,res,4),np.uint8);pad=3
    def wrap(x,mode):return np.clip(x,0,.999999) if mode==33071 else np.minimum(1-np.abs(x%2-1),.999999) if mode==33648 else x%1
    for ((p,ids,uv,new),group,lo,span,weight),(x,y,w,h) in zip(charts,boxes):
        inner=np.array([w-2*pad-1,h-2*pad-1]);new[group]=(np.array([x+pad+.5,y+pad+.5])+(uv[ids[group]]-lo)/span*inner)/res
        yy,xx=np.mgrid[:h,:w];q=np.stack((np.clip((xx-pad)/inner[0],0,1),np.clip((yy-pad)/inner[1],0,1)),axis=-1)*span+lo;sx=wrap(q[...,0],wraps[0])*src.shape[1]-.5;sy=wrap(q[...,1],wraps[1])*src.shape[0]-.5;ix=np.floor(sx).astype(int);iy=np.floor(sy).astype(int);fx=(sx-ix)[...,None];fy=(sy-iy)[...,None]
        def bound(i,n,mode):return i%n if mode==10497 else np.clip(i,0,n-1)
        x0=bound(ix,src.shape[1],wraps[0]);x1=bound(ix+1,src.shape[1],wraps[0]);y0=bound(iy,src.shape[0],wraps[1]);y1=bound(iy+1,src.shape[0],wraps[1]);atlas[y:y+h,x:x+w]=np.uint8(np.clip((src[y0,x0]*(1-fx)+src[y0,x1]*fx)*(1-fy)+(src[y1,x0]*(1-fx)+src[y1,x1]*fx)*fy+.5,0,255))
    binary=bytearray(glb.binary)
    def add(data,target=None):
        binary.extend(b'\0'*(-len(binary)%4));offset=len(binary);binary.extend(data);v={'buffer':0,'byteOffset':offset,'byteLength':len(data)}
        if target:v['target']=target
        d['bufferViews'].append(v);return len(d['bufferViews'])-1
    def attr(arr,typ,component=5126,position=False):
        arr=np.ascontiguousarray(arr);a={'bufferView':add(arr.tobytes(),34962),'componentType':component,'count':len(arr),'type':typ}
        if position:a.update(min=arr.min(0).tolist(),max=arr.max(0).tolist())
        d['accessors'].append(a);return len(d['accessors'])-1
    ui=max([int(k.split('_')[1]) for p,_,_,_ in targets for k in p['attributes'] if k.startswith('TEXCOORD_')]+[-1])+1;newmat=len(d['materials']);d['materials'].append(material)
    for p,ids,uv,new in targets:
        attrs={}
        for k,i in p['attributes'].items():
            a=d['accessors'][i];arr=accessor(glb,i)[ids.ravel()];ct=a['componentType']
            if a.get('normalized'):arr=arr.astype('<f4');ct=5126
            attrs[k]=attr(arr,a['type'],ct,k=='POSITION')
        attrs['TEXCOORD_'+str(ui)]=attr(new.reshape(-1,2),'VEC2');p['attributes']=attrs;p.pop('indices',None);p['material']=newmat
    images=d.setdefault('images',[]);images.append({'bufferView':add(png(Image.fromarray(atlas))),'mimeType':'image/png','name':'Rebel UV chart atlas'});samplers=d.setdefault('samplers',[]);samplers.append({'wrapS':33071,'wrapT':33071,'minFilter':9729,'magFilter':9729});textures=d.setdefault('textures',[]);textures.append({'source':len(images)-1,'sampler':len(samplers)-1});pb['baseColorTexture']={'index':len(textures)-1,'texCoord':ui};material['name']=material.get('name','Material')+' · Chart UV';d['buffers'][0]['byteLength']=len(binary);report={'triangles':sum(len(t[1]) for t in targets),'charts':len(charts),'resolution':res,'material':newmat,'meshes':sorted(chosen),'method':'UV chart shelf atlas','cell_pixels':0};d['asset'].setdefault('extras',{})['rebelRepack']=report
    out=encode(d,bytes(binary),glb.other);scene=Scene(GLB(out));_,_,check=scene.raster(newmat,sorted(chosen),(res,res),padding=0)
    if check['overlap_texels'] or check['out_of_range_triangles']:raise ValueError('Internal chart overlap detected; using unique triangle fallback')
    report['validation']=check;d['asset']['extras']['rebelRepack']=report;return encode(d,bytes(binary),glb.other),report
