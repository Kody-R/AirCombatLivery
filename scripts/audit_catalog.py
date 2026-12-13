import os,sys,json,itertools
from pathlib import Path
import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app/src/main/python'))
from livery.engine import PATTERNS,PALETTES,generate
from livery.catalog import SIGNATURES
out=Path(sys.argv[1] if len(sys.argv)>1 else 'catalog-audit-output');out.mkdir(parents=True,exist_ok=True)
def lab(colors):
    x=np.array([tuple(bytes.fromhex(c[1:])) for c in colors])/255
    x=np.where(x>.04045,((x+.055)/1.055)**2.4,x/12.92)
    xyz=x@np.array([[.4124564,.2126729,.0193339],[.3575761,.7151522,.1191920],[.1804375,.0721750,.9503041]])/np.array([.95047,1,1.08883]); f=np.where(xyz>(6/29)**3,xyz**(1/3),xyz/(3*(6/29)**2)+4/29)
    return np.column_stack([116*f[:,1]-16,500*(f[:,0]-f[:,1]),200*(f[:,1]-f[:,2])])
P={k:lab(v) for k,v in PALETTES.items()};pairs=[]
for a,b in itertools.combinations(P,2):
    if len(P[a])!=len(P[b]):continue
    m=cdist(P[a],P[b]);i,j=linear_sum_assignment(m);pairs.append((round(m[i,j].mean(),2),a,b))
pairs.sort();print('closest palettes',pairs[:20]);within=[]
for n,p in P.items():
    d=cdist(p,p);np.fill_diagonal(d,np.inf);within.append((round(float(d.min()),2),n))
print('closest within',sorted(within)[:12]);print('exact hex collisions',[(a,b,sorted(set(PALETTES[a])&set(PALETTES[b]))) for a,b in itertools.combinations(P,2) if set(PALETTES[a])&set(PALETTES[b])])
colors=['#e8e8e8','#a0a0a0','#585858','#181818']; scores={};arrays={};
for p in PATTERNS:
    arrays[p]=[np.asarray(generate((128,128),{'pattern':p,'colors':colors,'seed':seed,'scale':69,'rotation':0,'finish':'Original'}).convert('L'),float).ravel() for seed in (42,97,211)]
for a,b in itertools.combinations(PATTERNS,2):
    if a=='Solid' or b=='Solid':continue
    corr=np.mean([np.corrcoef(x,y)[0,1] for x,y in zip(arrays[a],arrays[b])]);scores[a,b]=round(float(corr),3)
rank=sorted([(v,*k) for k,v in scores.items()],reverse=True);print('closest pattern correlations',rank[:25]);
report={'palette_pairs_mean_delta_e76':pairs,'closest_internal_color_delta_e76':sorted(within),'pattern_pairs_mean_pixel_correlation':rank,'settings':{'seeds':[42,97,211],'scale':69,'rotation':0,'colors':colors},'notes':'Equal-size palette pairs matched by minimum total Euclidean CIELAB distance; no usage weighting. Correlations are spatial pixel Pearson correlations, not perceptual similarity.'}
(out/'Catalog_Audit_Metrics.json').write_text(json.dumps(report,indent=2))
