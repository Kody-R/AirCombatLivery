"""Original decorative skin collection. Separate algorithms; no legacy generator changes."""
import numpy as np
from PIL import Image, ImageFilter

# Distinct structural families, not merely different noise weights.
REVISED=['Flecktarn Clusters','Spray Stencil','Angular Splinter','Honeycomb Armor']
ARTISTIC=['Lightning Veins','Lava Cracks','Glitch Blocks','Marbled Swirl','Prismatic Facets','Halftone Pop','Candy Spiral','Hardline Chevron','Galaxy Nebula','Carbon Weave','Contour Lines','Graffiti Shards']
PATTERN_GROUPS={'Refined camouflage':REVISED,'Game & showcase':ARTISTIC}
LEGACY_VARIANTS=['Flecktarn','Micro Digital','Stormcloud','Spray Paint','Splinter','Geometric','Marshland','Tundra','Hexagonal','Mosaic','Phantom','Spectral']
PALETTE_LEGACY=['Blackout','Concrete','Gunmetal','Slate','Swamp','Ice Storm','Silver Shadow','Storm Front','Sahara','Graphite','Obsidian']
NEW_PALETTES={
 'Neon & cyber':{
  'Cyber Pulse':['#101020','#00E5FF','#FF007F','#7B35FF'], 'Toxic Reactor':['#121910','#B7FF00','#42D64D','#087E68'],
  'Synthwave Sunset':['#25154B','#FF2B88','#FFAA32','#4ED6F0'], 'Electric Frost':['#071C3C','#E9FBFF','#00A8FF','#54F6D2'],
  'Ultraviolet':['#150B28','#7429E8','#DC7DFF','#F7E8FF'], 'Laser Grid':['#15171F','#FF343F','#01D7E0','#F3F5FA']},
 'Elemental & cosmic':{
  'Molten Core':['#21161A','#D72510','#FF8B00','#FFF0A0'], 'Thunderstorm':['#182447','#365BBF','#A4D5FF','#FBF8FF'],
  'Nebula Bloom':['#0B102A','#7336A9','#DF4F97','#51C9E5'], 'Solar Flare':['#3D1221','#FC4A1A','#FFC233','#FFF8D0'],
  'Venom Jungle':['#0B251A','#19894C','#A6E22E','#FFF169'], 'Glacial Rift':['#103449','#56A6C3','#D6F8FF','#4664D3']},
 'Graphic & collector':{
  'Cherry Bomb':['#211A20','#D81648','#FF7894','#F8F4E7'], 'Candy Rush':['#F6C6FF','#E940A5','#40E6D4','#FEF68A'],
  'Royal Ace':['#151020','#6A1D9A','#D9A836','#FFF1C4'], 'Crimson Carbon':['#111419','#565B63','#BD1026','#F65D51'],
  'Ocean Pop':['#06336D','#00B6D9','#FFCF25','#F9F9F9'], 'Comic Clash':['#1C1B20','#F9DF27','#F13C35','#24A4DE'],
  'Prism Shift':['#EE367E','#FFAD37','#F7E665','#24D2B5','#4276E8','#8D43D8'], 'Acid Graffiti':['#24192B','#E9FF39','#FF49B0','#24D7BE']},
 'Premium metals':{
  '24K Gold':['#FFCF78'], 'Sterling Silver':['#E5E8ED'], 'Rose Gold':['#E9A68F'], 'Black Chrome':['#494D54'],
  'Champagne Gold':['#E8D0A3'], 'Platinum':['#F2F0E8'], 'Gold & Onyx':['#14151A','#FFCF78','#8C6A34'], 'Silver & Cobalt':['#E5E8ED','#17396F','#58697C']}}
PLATED_FINISHES={'Polished Plating':(.10,1.,100,0,0),'Brushed Plating':(.32,1.,100,0,0),'Satin Plating':(.48,1.,100,0,0)}
# name, generator, palette, finish, scale
LOOKS=[('Neon Overdrive','Lightning Veins','Cyber Pulse','Semi-Gloss',75),('Reactor Leak','Lava Cracks','Toxic Reactor','Satin',72),('Retro Future','Hardline Chevron','Synthwave Sunset','Semi-Gloss',80),('Frozen Voltage','Lightning Veins','Electric Frost','Semi-Gloss',70),('Purple Reign','Prismatic Facets','Ultraviolet','Satin',70),('System Error','Glitch Blocks','Laser Grid','Semi-Gloss',76),('Magma Break','Lava Cracks','Molten Core','Satin',73),('Ion Storm','Lightning Veins','Thunderstorm','Satin',78),('Deep Space','Galaxy Nebula','Nebula Bloom','Semi-Gloss',70),('Solar Burn','Marbled Swirl','Solar Flare','Semi-Gloss',76),('Venom Strike','Honeycomb Armor','Venom Jungle','Satin',69),('Ice Fracture','Angular Splinter','Glacial Rift','Satin',76),('Cherry Riot','Graffiti Shards','Cherry Bomb','Semi-Gloss',72),('Sugar Rush','Candy Spiral','Candy Rush','Gloss',80),('Royal Artifact','Contour Lines','Royal Ace','Satin Plating',78),('Carbon Fury','Carbon Weave','Crimson Carbon','Satin',70),('Ocean Splash','Halftone Pop','Ocean Pop','Semi-Gloss',75),('Comic Impact','Halftone Pop','Comic Clash','Satin',68),('Prismatic Rush','Prismatic Facets','Prism Shift','Gloss',74),('Acid Riot','Graffiti Shards','Acid Graffiti','Semi-Gloss',76),('Gold Plated','Solid','24K Gold','Polished Plating',75),('Silver Plated','Solid','Sterling Silver','Polished Plating',75),('Brushed Gold','Solid','24K Gold','Brushed Plating',75),('Brushed Silver','Solid','Sterling Silver','Brushed Plating',75),('Rose Gold Plated','Solid','Rose Gold','Polished Plating',75),('Black Chrome Plated','Solid','Black Chrome','Polished Plating',75),('Champagne Gold Plated','Solid','Champagne Gold','Satin Plating',75),('Platinum Plated','Solid','Platinum','Polished Plating',75),('Onyx & Gold','Hardline Chevron','Gold & Onyx','Polished Plating',80),('Cobalt & Silver','Angular Splinter','Silver & Cobalt','Polished Plating',80)]

def field(size,s):
    w,h=size; n=len(s['colors']); cols=np.array([tuple(bytes.fromhex(c[1:])) for c in s['colors']],np.uint8)
    if n==1:return Image.new('RGB',size,tuple(cols[0]))
    rng=np.random.default_rng(s['seed']); y,x=np.mgrid[:h,:w].astype(np.float32);x/=w;y/=h
    a=np.deg2rad(s['rotation']);x,y=(x-.5)*np.cos(a)+(y-.5)*np.sin(a)+.5,-(x-.5)*np.sin(a)+(y-.5)*np.cos(a)+.5
    x/=s['directional_stretch']/100; g=max(3,round((3+15*(1-s['scale']/105))*(.65+s['complexity']/100)));k=s['pattern']; phase=rng.uniform(0,2*np.pi)
    def noise(a,b=None):
        # Periodic bilinear field, bounded arrays, portable NumPy implementation.
        from scipy.ndimage import map_coordinates
        a=max(2,int(a));b=max(2,int(b or a));grid=rng.random((b,a),dtype=np.float32)
        return map_coordinates(grid,[y*b,x*a],order=1,mode='grid-wrap',prefilter=False)
    def cells(count,aspect=1):
        from scipy.spatial import cKDTree
        pts=rng.random((max(8,int(count)),2));pts[:,1]*=aspect
        dist,idx=cKDTree(pts).query(np.stack([x%1,(y%1)*aspect],-1),k=2)
        return rng.integers(0,n,len(pts))[idx[...,0]],dist[...,1]-dist[...,0]
    def rank(f):return np.minimum(n-1,np.floor(np.clip(f,0,.999999)*n).astype(np.intp))
    if k=='Flecktarn Clusters':
        im=Image.new('RGB',size,tuple(cols[0]));from PIL import ImageDraw
        d=ImageDraw.Draw(im);radius=max(1,int(min(size)/(g*15)))
        for _ in range(g*g*5):
            cx,cy=rng.uniform(0,w),rng.uniform(0,h);color=tuple(cols[rng.integers(1,n)])
            for j in range(8):
                t=rng.uniform(0,2*np.pi);r=rng.uniform(0,radius*4);u=cx+np.cos(t)*r;v=cy+np.sin(t)*r;rr=rng.uniform(radius*.6,radius*1.7);d.ellipse((u-rr,v-rr,u+rr,v+rr),fill=color)
        return im.filter(ImageFilter.GaussianBlur(max(size)*s['softness']/20000)) if s['softness'] else im
    if k=='Spray Stencil':
        a=noise(g//2);b=noise(g*12); idx=np.where(a>.58,1,0);idx=np.where((abs(a-.58)<.10)&(b>.57),n-1,idx);idx=np.where((a<.35)&(b>.72),min(2,n-1),idx)
    elif k=='Angular Splinter':
        # diagonal triangular pieces, edge accents and long directional sections
        xx=x*g*.75+y*g*.37;yy=y*g*.5;u=xx%1;v=yy%1;ix=np.floor(xx).astype(int);iy=np.floor(yy).astype(int);idx=(ix*37+iy*19+(u+v>1)*11+int(s['seed']))%n
    elif k=='Honeycomb Armor':
        yy=y*g*1.3;xx=x*g*1.15+(np.floor(yy)%2)*.5;u=np.abs(xx%1-.5);v=np.abs(yy%1-.5);dist=np.maximum(u,v*.85+u*.50);idx=np.where(dist>.43,0,1+(np.floor(xx).astype(int)*13+np.floor(yy).astype(int)*7+int(s['seed']))%max(1,n-1));idx=np.where((dist>.35)&(dist<=.43),n-1,idx)
    elif k=='Lightning Veins':
        a=noise(g//2);b=noise(g*2);line=np.abs(np.sin((x+y*.65+a*.48+b*.06)*g*2.6+phase));idx=np.where(line<.055,n-1,np.where(line<.20,min(2,n-1),np.where(line<.36,1,0)))
    elif k=='Lava Cracks':
        a,edge=cells(g*g*.8);idx=np.where(edge<.006,n-1,np.where(edge<.017,min(2,n-1),np.where(edge<.033,1,0)))
    elif k=='Glitch Blocks':
        a=noise(g*2,g*8);b=noise(g*9,g*2);idx=np.where(a>.65,rank(b),np.where(b<.16,n-1,0));idx=np.where((y*g*9%1<.12)&(a>.43),1,idx)
    elif k=='Marbled Swirl':
        a=noise(g//2);b=noise(g);f=(np.sin((x*.9+y*.4+a*.9+b*.16)*g*3+phase)+1)/2;idx=rank(f)
    elif k=='Prismatic Facets':
        xx=x*g;yy=y*g;u=xx%1;v=yy%1;idx=(np.floor(xx).astype(int)*5+np.floor(yy).astype(int)*3+((u>v)*1+(u+v>1)*2)+int(s['seed']))%n
    elif k=='Halftone Pop':
        a=noise(g//2);d=np.hypot(x*g*2%1-.5,y*g*2%1-.5);idx=np.where(d<.12+a*.34,n-1,rank(a*.78))
    elif k=='Candy Spiral':
        r=np.hypot(x-.5,y-.5);t=np.arctan2(y-.5,x-.5);idx=rank((t/(2*np.pi)*2+r*g*.75+phase/(2*np.pi))%1)
    elif k=='Hardline Chevron':idx=rank(((y+abs((x%1)-.5)*.85)*g*.65+phase/(2*np.pi))%1)
    elif k=='Galaxy Nebula':
        a=noise(g//3);b=noise(g*2);c=noise(g*14);f=np.clip(a*.75+b*.25,0,1);idx=rank(f);idx=np.where(c>.94,n-1,idx)
    elif k=='Carbon Weave':
        u=x*g*5;v=y*g*5;odd=(np.floor(u).astype(int)+np.floor(v).astype(int))%2;d=np.where(odd,u%1,v%1);idx=np.where(d<.12,0,np.where(d>.86,n-1,odd%max(1,n-1)+1))%n
    elif k=='Contour Lines':
        a=noise(g//2);b=noise(g);line=(a*g*1.2+b*.18)%1;idx=np.where(line<.13,n-1,rank(a*.7))
    elif k=='Graffiti Shards':
        a,edge=cells(g*g*.45,1.9);line=(y+x*.6+noise(g//2)*.2)*g*2%1;idx=np.where(edge<.009,0,np.where(line<.12,n-1,a))
    else:raise ValueError('Unknown showcase pattern')
    # Equal rank bands follow color order; weights remap occupied rank bands if provided.
    if s.get('weights'):
        # Spatial coverage is a best effort, not exact for discrete geometric masks.
        q=np.cumsum(np.array(s['weights'],float)/sum(s['weights']))[:-1];idx=np.searchsorted(q,(idx+.5)/n)
    im=Image.fromarray(cols[np.clip(idx,0,n-1).astype(np.intp)])
    return im.filter(ImageFilter.GaussianBlur(max(size)*s['softness']/20000)) if s['softness'] else im
