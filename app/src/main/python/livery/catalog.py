"""Original procedural designs and curated artistic palettes (not operational camouflage claims)."""
FAMILIES={
'Environmental':['Brushstroke','Lizard','Rainfall','Flecktarn','Marshland','Multiscale','Brushwood','Sandstorm','Tundra','Frostbite','Volcanic','Sandstone','Coastal Reef','Stormcloud'],
'Game-inspired':['Spray Paint','Stencil Mesh','Reptilian','Dragon Scale','Topographic','Digital Tiger','Digital Splinter','Micro Digital','Macro Digital','Shattered Glass','Carbon Mist','Warpaint','Distressed Stencil','Ghost Stripe'],
'Experimental':['Hexagonal','Facet','Fractured Slate','Quantum Fragment','Mosaic','Voronoi','Tessellation','Adaptive Gradient','Phantom','Circuit','Shatterwave','Obsidian','Monolith','Spectral','Vector','Anomaly']}
PALETTE_GROUPS={
'Desert & Arid':'''Sahara dbc8a2 bda47a 947b58 685441
Choco Chip d6bc8e b69a73 7b5a40 e6d8b8 2e2926
Red Canyon c4a17b a77859 805343 51463c
Desert Night 797e62 525b48 a49f83 333c35
Dust Devil b6aea0 8c8375 686359 d2c8b5
Outback b4956a 886c46 6d5941 85836a
Burnt Sand c3af86 a68c64 78634c 51483f''',
'Woodland & Tropical':'''Pine Forest 747d57 47533c 2f382b 82745e
Vietnam SEA b49a68 536047 344635 797b62
Deep Jungle 526743 354b33 26372a 7c8156
Swamp 777c55 4c533d 343b2e 8e8869
Autumn Forest 9a865d 77573b 504c36 b4a27f
Boreal 647268 40534a 303f39 929b87
Dry Grassland a9a17c 858560 63674b 484e3c''',
'Arctic & Mountain':'''Arctic Ghost e2e5e3 b1babd 7f8a92 424d55
Glacier dce6ea 9eb8c5 658694 536772
Winter Forest d1d5cb 929b8d 58665c 3d4942
Alpine Stone b5b5aa 8c8e86 626962 414844
Polar Night a1abb5 727f8e 475569 293542
Ice Storm d2dce3 a5b6c4 6e8799 4b6073''',
'Maritime & Aviation':'''Deep Ocean 637d91 405a71 293f54 91a4ae
Pacific a4b7c0 718d9f 426078 304553
North Atlantic 89989e 5c707b 3d515c 293b45
Carrier Gray b1b6b8 8c969d 646e78 414e5b
Storm Front a6adb3 7d8793 56616e 343d4b
High Altitude c3cbd2 a1b1c1 8496aa 677b90
Blue Aggressor b7bec5 7795b4 476887 31475c''',
'Urban & Industrial':'''Concrete b5b5af 90938f 636966 434947
Urban Night 777b80 535b65 353c45 242a30
Industrial Ash 9b9991 75766f 535550 363a38
Steelworks 9ca4a7 68757c 48565f 2c363d
Slate 879096 626b75 424d58 303b45
Urban Ruin a59c89 7a786b 575c57 393f3c''',
'Stealth & Experimental':'''Blackout 32363a 22262a 41464b 53595c
Obsidian 181d21 292e33 393f46 4e555c
Graphite 66696b 4b5054 34393d 252a2d
Phantom 969da3 858d95 747e87 626d77
Midnight Blue 283746 354957 465b6b 1c2934
Black Copper 363532 55473d 796957 252726
Gunmetal 7a8288 555e65 38434a 262e35
Silver Shadow afb5b8 969fa5 77818a 5d6871
Titanium 92918c 737773 585f60 b0aea5
Dark Olive 626957 474f40 343c32 818575'''}
import re
CURATED={}; GROUPS={}
for group,lines in PALETTE_GROUPS.items():
    GROUPS[group]=[]
    for line in lines.splitlines():
        name,*colors=re.split(r' (?=[0-9a-f]{6}(?: |$))',line)
        CURATED[name]=['#'+c for c in colors];GROUPS[group].append(name)
# (roughness multiplier, optional metallic factor, contrast, weathering, texture grain)
FINISHES={'Ultra Matte':(1,None,100,0,0),'Military Matte':(.92,None,100,0,0),'Satin':(.65,None,100,0,0),'Semi-Gloss':(.38,None,100,0,0),'Metallic Gray':(.5,.55,95,0,0),'Ceramic':(.72,.05,90,0,0),'Polymer':(.85,.02,100,0,12),'Carbon Composite':(.72,.1,90,0,18),'Distressed Matte':(.95,None,90,35,8),'Oxidized Metal':(.9,.35,80,45,10),'Factory Fresh':(.55,None,100,0,0),'Sun Bleached':(.95,None,72,30,5)}
SIGNATURES={}
for line in '''Desert Viper|Reptilian|Sahara
Arctic Phantom|Fractured Slate|Arctic Ghost
Night Reaper|Hexagonal|Obsidian
Pacific Predator|Digital Splinter|Pacific
Iron Ghost|Topographic|Gunmetal
Copperhead|Digital Tiger|Red Canyon
Black Mamba|Dragon Scale|Blackout
Tundra Hunter|Multiscale|Winter Forest
Storm Raven|Stormcloud|Storm Front
Urban Spectre|Micro Digital|Urban Night
Glacier Wolf|Shatterwave|Glacier
Jungle Stalker|Brushwood|Deep Jungle
Sand Wraith|Sandstorm|Dust Devil
Silent Thunder|Facet|Graphite
Midnight Falcon|Ghost Stripe|Midnight Blue
Ashen Dragon|Reptilian|Industrial Ash
Ironclad|Monolith|Steelworks
Pale Rider|Spray Paint|Alpine Stone
Ghost Protocol|Quantum Fragment|Phantom
Dust Reaper|Flecktarn|Burnt Sand'''.splitlines():
    name,pattern,palette=line.split('|');group=next(g for g,v in GROUPS.items() if palette in v);SIGNATURES[name]={'name':name,'category':group,'palette':palette,'settings':{'pattern':pattern,'colors':CURATED[palette],'scale':72,'rotation':0,'seed':42+len(SIGNATURES),'finish':'Military Matte','contrast':80 if palette in ('Phantom','Obsidian','Blackout','Midnight Blue') else 100}}

# v0.4.1 additions: do not redefine any legacy name or palette.
from .showcase import NEW_PALETTES, PATTERN_GROUPS, PLATED_FINISHES, LOOKS, LEGACY_VARIANTS, PALETTE_LEGACY
FAMILIES.update(PATTERN_GROUPS)
for group,entries in NEW_PALETTES.items():
    GROUPS[group]=list(entries);CURATED.update(entries)
FINISHES.update(PLATED_FINISHES)
for name,pattern,palette,finish,scale in LOOKS:
    group=next(g for g,v in GROUPS.items() if palette in v)
    SIGNATURES[name]={'name':name,'category':group,'palette':palette,'settings':{'pattern':pattern,'colors':CURATED[palette],'scale':scale,'rotation':0,'seed':42+len(SIGNATURES),'finish':finish,'contrast':100,'detail':15 if finish in PLATED_FINISHES else 55}}
