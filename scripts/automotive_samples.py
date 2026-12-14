"""Generate actual sample sheets. Optional GLB argument makes an aircraft comparison."""
from pathlib import Path
import sys,hashlib
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'app/src/main/python'))
from PIL import Image,ImageDraw,ImageFont
from livery.automotive import PRESETS,LAYOUTS,maps,sample,carrier
from livery.engine import GLB
from livery.advanced import bake
from livery.assist import inspect
from livery.rendering import Preview
from livery.workspace import validate_export
from mobile_effects import layers_for
OUT=ROOT/'docs/automotive_samples';OUT.mkdir(parents=True,exist_ok=True)
def font(n,bold=False):
    try:return ImageFont.truetype('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf',n)
    except OSError:return ImageFont.load_default()
FG='#e9eef5';MUTED='#a3b5c6';ACCENT='#e6ba78';BG='#111923'
def header(d,title,subtitle):d.text((30,18),title,font=font(33,True),fill=FG);d.text((32,63),subtitle,font=font(19),fill=MUTED)
def make_catalog():
    w=1800;cw=174;ch=194;im=Image.new('RGB',(w,10*ch+113),BG);d=ImageDraw.Draw(im);header(d,'REBEL  /  AUTOMOTIVE PAINT STUDIO','100 procedural paint samples  •  v0.8.0  •  approximate sample lighting')
    for i,(name,q) in enumerate(PRESETS.items()):
        row,col=divmod(i,10);x=30+col*cw;y=108+row*ch
        if col==0:d.text((x,y),q['category'].upper(),font=font(17,True),fill=ACCENT)
        im.paste(sample(q,128).resize((150,150)),(x,y+24));d.text((x+1,y+176),name,font=font(13),fill=FG)
    im.save(OUT/'Rebel_v080_Automotive_Catalog.png')
def make_layouts():
    w=1260;im=Image.new('RGB',(w,890),BG);d=ImageDraw.Draw(im);header(d,'AUTOMOTIVE GRAPHICS','Generated base-color layouts on a flat reference panel; aircraft projection uses model coordinates.')
    for i,k in enumerate(LAYOUTS):
        row,col=divmod(i,4);x=30+col*305;y=112+row*190
        q={**PRESETS['Candy Sapphire'],'layout':k,'graphicColor':'#F3C157','thirdColor':'#D84456','graphicMetallic':.9,'graphicRoughness':.1};base,_,_=maps((280,128),q);im.paste(base,(x,y));d.text((x,y+140),k,font=font(19),fill=FG)
    im.save(OUT/'Rebel_v080_Automotive_Layouts.png')
def make_aircraft(path):
    raw=Path(path).read_bytes();g=GLB(raw);report=inspect(g);chosen=[[x['material'],x['mesh']] for x in report['surfaces'] if x['suggested']];assert chosen
    names=['Racing Red','Candy Apple Red','Midnight Blue','Venom Shift','Matte Graphite','Liquid Gold'];im=Image.new('RGB',(1470,1720),BG);d=ImageDraw.Draw(im);header(d,'AUTOMOTIVE FINISHES  /  F-22','Actual GLB bakes and offline CPU photography, same camera and lighting. No GPU screenshot.')
    for i,name in enumerate(names):
        q=PRESETS[name];layers=layers_for(g,report,{'chosen':chosen,'effect':carrier(q)},1024);out=GLB(bake(g,layers)[0]);assert validate_export(out,g)['valid'];assert Path(path).read_bytes()==raw
        preview=Preview(out).render('three-quarter',640,report['forward'],'auto-showroom',lighting={'studioLighting':True,'reflectionStrength':.9,'exposure':1.15,'ambient':.5});x=30+(i%2)*720;y=108+(i//2)*530;im.paste(preview.convert('RGB'),(x+20,y));d.text((x+20,y+488),name+'  /  '+q['category'],font=font(23,True),fill=FG)
    im.save(OUT/'Rebel_v080_Aircraft_Comparison.png')
if __name__=='__main__':
    make_catalog();make_layouts()
    if len(sys.argv)>1:make_aircraft(sys.argv[1])
