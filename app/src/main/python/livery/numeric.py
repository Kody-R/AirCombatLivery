"""Narrow NumPy alternatives to the three SciPy operations used by RLS.
Prefer SciPy when installed. The fallback is explicitly selectable for tests.
"""
import os
import numpy as np
try:
    if os.environ.get('REBEL_NUMPY_ONLY')=='1': raise ImportError('NumPy fallback selected')
    from scipy.ndimage import map_coordinates as _map, distance_transform_edt as _edt
    from scipy.spatial import cKDTree as _tree
    BACKEND='scipy'
except ImportError:
    _map=_edt=_tree=None
    BACKEND='numpy'

def map_coordinates(a,coordinates,order=1,mode='constant',prefilter=True):
    if _map is not None:return _map(a,coordinates,order=order,mode=mode,prefilter=prefilter)
    a=np.asarray(a); y,x=np.broadcast_arrays(*coordinates); h,w=a.shape
    if order not in (0,1) or mode not in ('constant','grid-wrap'):raise ValueError('Unsupported interpolation')
    def at(yy,xx):
        if mode=='grid-wrap':return a[yy%h,xx%w]
        return a[np.clip(yy,0,h-1),np.clip(xx,0,w-1)]
    if order==0:out=at(np.floor(y+.5).astype(np.intp),np.floor(x+.5).astype(np.intp))
    else:
        yi=np.floor(y).astype(np.intp);xi=np.floor(x).astype(np.intp);fy=y-yi;fx=x-xi
        out=(at(yi,xi)*(1-fx)+at(yi,xi+1)*fx)*(1-fy)+(at(yi+1,xi)*(1-fx)+at(yi+1,xi+1)*fx)*fy
    if mode=='constant':out=np.where((y>=0)&(y<=h-1)&(x>=0)&(x<=w-1),out,0)
    return out.astype(a.dtype,copy=False)

class NumpyTree:
    """Exact two-neighbor search using a balanced bounding-box tree, chunked queries."""
    def __init__(self,points):
        self.points=np.asarray(points,dtype=np.float64)
        def build(ids):
            pts=self.points[ids];lo=pts.min(0);hi=pts.max(0)
            if len(ids)<=12:return (lo,hi,ids,None,None)
            axis=int(np.argmax(hi-lo));ids=ids[np.argsort(pts[:,axis])];mid=len(ids)//2
            return (lo,hi,None,build(ids[:mid]),build(ids[mid:]))
        self.root=build(np.arange(len(self.points)))
    def query(self,q,k=2):
        if k!=2 or len(self.points)<2:raise ValueError('Two nearest neighbors required')
        q=np.asarray(q,dtype=np.float64);shape=q.shape[:-1];flat=q.reshape(-1,2);D=np.empty((len(flat),2));I=np.empty((len(flat),2),np.intp)
        for start in range(0,len(flat),32768):
            p=flat[start:start+32768];d=np.full((len(p),2),np.inf);idx=np.full((len(p),2),-1,np.intp)
            def visit(node,rows):
                if not len(rows):return
                lo,hi,ids,l,r=node;pos=p[rows];delta=np.maximum(np.maximum(lo-pos,pos-hi),0);rows=rows[(delta*delta).sum(1)<=d[rows,1]]
                if not len(rows):return
                if ids is not None:
                    delta=p[rows,None,:]-self.points[ids][None,:,:];ds=(delta*delta).sum(2);all_d=np.concatenate((d[rows],ds),1);all_i=np.concatenate((idx[rows],np.broadcast_to(ids,(len(rows),len(ids)))),1);order=np.argsort(all_d,axis=1,kind='stable')[:,:2];d[rows]=np.take_along_axis(all_d,order,1);idx[rows]=np.take_along_axis(all_i,order,1);return
                # Visit nearer child first per query for effective pruning.
                axis=int(np.argmax(hi-lo));split=(l[1][axis]+r[0][axis])/2;left=p[rows,axis]<=split;a=rows[left];b=rows[~left];visit(l,a);visit(r,b);visit(r,a);visit(l,b)
            visit(self.root,np.arange(len(p)));D[start:start+len(p)]=np.sqrt(d);I[start:start+len(p)]=idx
        return D.reshape(*shape,2),I.reshape(*shape,2)

def cKDTree(points):return _tree(points) if _tree is not None else NumpyTree(points)

def padding_indices(covered,padding):
    """Only nearest covered pixels within the requested radius are needed.
    Search squared-distance-ordered shifts, avoiding a full unbounded EDT.
    """
    if _edt is not None:
        dist,idx=_edt(~covered,return_indices=True);return (dist<=padding)&~covered,idx
    h,w=covered.shape;pad=np.zeros_like(covered);idx=np.zeros((2,h,w),np.int32)
    offsets=sorted((dy*dy+dx*dx,dy,dx) for dy in range(-padding,padding+1) for dx in range(-padding,padding+1) if 0<dy*dy+dx*dx<=padding*padding)
    for _,dy,dx in offsets:
        y0=max(0,-dy);y1=min(h,h-dy);x0=max(0,-dx);x1=min(w,w-dx)
        target=np.s_[y0:y1,x0:x1];src=np.s_[y0+dy:y1+dy,x0+dx:x1+dx];hit=covered[src]&~covered[target]&~pad[target]
        yy,xx=np.nonzero(hit);yy+=y0;xx+=x0;idx[0,yy,xx]=yy+dy;idx[1,yy,xx]=xx+dx;pad[yy,xx]=True
    return pad,idx
