"""Regenerate documentation swatches from the actual workshop engine."""
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'app/src/main/python'))
from livery.effects import normalize,textures,sample
from livery.workshop import RELIEFS,normalize_workshop,relief_maps

def font(s):return ImageFont.load_default(size=s)
def render(destination):
    destination=Path(destination);destination.mkdir(parents=True,exist_ok=True)
    presets=['Mirror Silver','Mirror Gold','Mirror Gold','Black Chrome','Black Chrome','Damascus Steel','Titanium Blue','Rose Gold','Anodized Candy','Prism Shift']
    im=Image.new('RGB',(1500,1590),'#111a24');d=ImageDraw.Draw(im);d.text((24,20),'REBEL / ADVANCED SKIN WORKSHOP',font=font(36),fill='#edf5fb');d.text((24,65),'10 generated relief textures  •  Base color / normal map / lit material sample',font=font(22),fill='#adbfce')
    # Two cards per row, each with three actual engine outputs.
    for i,(name,preset) in enumerate(zip(RELIEFS[1:],presets)):
        x=24+(i%2)*735;y=110+(i//2)*292;d.rounded_rectangle((x,y,x+714,y+280),radius=12,fill='#1d2a38',outline='#344c60');d.text((x+14,y+10),name.upper(),font=font(23),fill='#f2c784');d.text((x+14,y+40),preset+' / seed 42',font=font(16),fill='#a7bccb')
        q=normalize({'preset':preset,'workshop':{'relief':name,'depth':.85,'frequency':1,'surfaceBlend':.8}});base,_=textures((216,216),q);_,normal=relief_maps((216,216),q['workshop'],q['seed']);lit=sample(q,256,'sphere').resize((216,216),Image.Resampling.LANCZOS)
        for j,(label,img) in enumerate(zip(('Base color','Normal map','Lit preview'),(base,normal,lit))):
            pos=x+14+j*234;im.paste(img.resize((216,188),Image.Resampling.LANCZOS),(pos,y+63));d.text((pos,y+255),label,font=font(16),fill='#b7cbd8')
    im.save(destination/'Rebel_v070_Surface_Workshop.png')
    combos=[('Neon Carbon','Neon Circuit','Carbon fiber','Hologrid',.32),('Royal Obsidian','Mirror Gold','Raised engraving','Obsidian Gold',.5),('Frozen Damascus','Frozen Pulse','Layered Damascus','Titanium Blue',.45),('Volcanic Alloy','Molten Core','Hammered metal','Plasma Burn',.26),('Prismatic Crystal','Prism Shift','Crystalline','Rainbow Foil',.35),('Candy Forged','Anodized Candy','Forged carbon','Synthwave Sunset',.3)]
    out=Image.new('RGB',(1200,860),'#111a24');d=ImageDraw.Draw(out);d.text((22,20),'REBEL / COLLECTOR COMBINATIONS',font=font(32),fill='#edf5fb');d.text((22,60),'Actual procedural UV samples and emissive maps',font=font(20),fill='#adbfce')
    for i,(label,preset,relief,secondary,w) in enumerate(combos):
        x=22+(i%2)*586;y=100+(i//2)*248;d.rounded_rectangle((x,y,x+568,y+234),radius=9,fill='#1d2a38',outline='#344c60');d.text((x+10,y+6),label,font=font(23),fill='#f2c784');d.text((x+10,y+34),f'{preset} + {secondary} ({w:.0%})',font=font(15),fill='#b7cbd8');q={'preset':preset,'workshop':{'relief':relief,'mix':[{'effect':{'preset':secondary},'weight':w}]}};base,em=textures((256,256),q);out.paste(base.resize((270,166)),(x+10,y+58));out.paste((em or Image.new('RGB',(256,256))).resize((270,166)),(x+288,y+58))
    out.save(destination/'Rebel_v070_Collector_Combinations.png')
if __name__=='__main__':render(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'docs/workshop_samples')
