"""Actual hybrid coating samples and optional aircraft bakes."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'app/src/main/python'))
from PIL import Image,ImageDraw
from livery.hybrid import catalog
from livery.automotive import sample,full_maps,carrier
from livery.engine import GLB
from livery.advanced import bake
from livery.assist import inspect
from livery.rendering import Preview
from livery.workspace import validate_export
from mobile_effects import layers_for
from automotive_samples import font,header,FG,MUTED,ACCENT,BG
OUT=ROOT/'docs/hybrid_samples';OUT.mkdir(parents=True,exist_ok=True)
def make_catalog():
    im=Image.new('RGB',(1260,1260),BG);d=ImageDraw.Draw(im);header(d,'REBEL  /  HYBRID LIVERY STUDIO','16 combinations  •  Actual generated coating samples  •  v0.9.0')
    for i,(name,q) in enumerate(catalog().items()):
        row,col=divmod(i,4);x=30+col*305;y=112+row*280
        im.paste(sample(q,256).resize((220,220)),(x+30,y));d.text((x,y+225),name,font=font(20,True),fill=FG);d.text((x,y+250),q['category']+'  /  '+q['hybrid']['pattern'],font=font(15),fill=MUTED)
    im.save(OUT/'Rebel_v090_Hybrid_Catalog.png')
def make_aircraft(path):
    raw=Path(path).read_bytes();g=GLB(raw);report=inspect(g);chosen=[[x['material'],x['mesh']] for x in report['surfaces'] if x['suggested']];assert chosen
    im=Image.new('RGB',(1430,1120),BG);d=ImageDraw.Draw(im);header(d,'HYBRID COATINGS  /  F-22','Actual GLB bakes and CPU photography. GPU-only sparkle and normal response not fully shown.')
    for i,name in enumerate(['Metallic Woodland','Pearl Splinter','Candy Carbon','Neon Digital']):
        q=catalog()[name];out=GLB(bake(g,layers_for(g,report,{'chosen':chosen,'effect':carrier(q)},1024))[0]);assert validate_export(out,g)['valid'];assert Path(path).read_bytes()==raw
        preview=Preview(out).render('three-quarter',640,report['forward'],'auto-showroom',lighting={'studioLighting':True,'reflectionStrength':.9,'exposure':1.15,'ambient':.5});x=30+(i%2)*700;y=110+(i//2)*505;im.paste(preview.convert('RGB'),(x,y));d.text((x,y+480),name,font=font(22,True),fill=FG)
    im.save(OUT/'Rebel_v090_Aircraft_Comparison.png')
if __name__=='__main__':
    make_catalog()
    if len(sys.argv)>1:make_aircraft(sys.argv[1])
