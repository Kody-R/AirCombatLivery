import io,zipfile,json,re
from .engine import generate,png,settings
from .advanced import bake
from .lab import contact_sheet

def batch(glb,layers,variants,decode_image,scene=None):
    if not 1<=len(variants)<=12:raise ValueError('Batch supports 1–12 variants')
    stream=io.BytesIO();manifest=[];entries=[]
    with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        for i,v in enumerate(variants):
            name=str(v.get('name','Variant'))[:80];safe=re.sub(r'[^A-Za-z0-9_-]+','-',name).strip('-') or 'variant';target=int(v.get('layer',0));ls=[dict(l) for l in layers]
            if not 0<=target<len(ls):raise ValueError('Invalid variant layer')
            ls[target]['settings']=settings({**ls[target]['settings'],**v['settings']});
            if 'imported' in v:ls[target]['imported']=v['imported']
            if v.get('mask'):ls[target]['mask']=v['mask']
            out,pr,reports=bake(glb,ls,decode_image,scene);stem=f'{i+1:02d}-{safe}';z.writestr(stem+'.glb',out);z.writestr(stem+'.png',pr[-1][0]);manifest.append({'name':name,'file':stem+'.glb','reports':reports,'settings':ls[target]['settings']});entries.append({'name':name,'settings':ls[target]['settings'],'imported':ls[target].get('imported')})
        z.writestr('manifest.json',json.dumps(manifest,indent=2));z.writestr('contact-sheet.png',png(contact_sheet(entries,decode_image=decode_image)))
    return stream.getvalue()
