"""Generate real samples from the effects engine, no external artwork needed."""
import argparse,sys
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'app/src/main/python'))
from livery.effects import PRESETS,textures,sample

def sheet(entries,title,subtitle,path):
    cols=5;cw=284;ch=256;rows=(len(entries)+cols-1)//cols;im=Image.new('RGB',(cols*cw+32,114+rows*ch),'#101822');d=ImageDraw.Draw(im)
    d.text((22,16),title,font=ImageFont.load_default(size=30),fill='#f3d18e');d.text((24,57),subtitle,font=ImageFont.load_default(size=17),fill='#b6c5d1');d.line((24,89,im.width-24,89),fill='#4a5c6b',width=2)
    for i,(name,cat,thumb,detail) in enumerate(entries):
        x=16+i%cols*cw;y=103+i//cols*ch;d.rounded_rectangle((x+5,y+5,x+cw-5,y+ch-5),radius=9,fill='#1e2b38',outline='#364958');thumb.thumbnail((cw-24,176),Image.Resampling.LANCZOS);im.paste(thumb,(x+(cw-thumb.width)//2,y+12+(176-thumb.height)//2));d.text((x+13,y+194),name,font=ImageFont.load_default(size=19),fill='#f5f6f8');d.text((x+13,y+219),cat+' | '+detail,font=ImageFont.load_default(size=13),fill='#a9b9c9')
    im.save(path,optimize=True)

def main(out):
    out.mkdir(parents=True,exist_ok=True);base=[];spheres=[];glow=[]
    for name,p in PRESETS.items():
        q={'preset':name};im,em=textures((384,256),q);detail=f'M {p["metallic"]:.2f} / R {p["roughness"]:.2f}'
        base.append((name,p['category'],im,detail));spheres.append((name,p['category'],sample(q,384,'sphere'),f'I {p["iridescence"]:.2f} / E {p["emission"]:.1f}'))
        if em:glow.append((name,p['category'],em,f'Emission {p["emission"]:.2f}'))
    sheet(base,'REBEL / SPECIAL EFFECTS / 01','30 actual generated base-color textures | no lighting baked into base samples',out/'Rebel_v050_Effect_Textures.png')
    sheet(spheres,'REBEL / SPECIAL EFFECTS / 02','30 actual sample-object renders | approximate lighting and reflections',out/'Rebel_v050_Effect_Materials.png')
    sheet(glow,'REBEL / SPECIAL EFFECTS / 03','Actual selective emissive maps | black pixels emit no light',out/'Rebel_v050_Emissive_Maps.png')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);main(p.parse_args().output)
