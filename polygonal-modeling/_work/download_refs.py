from pathlib import Path
import json, requests, io
from PIL import Image, ImageOps, ImageDraw, ImageFont
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(r'D:\polyg')
OUT=ROOT/'Референсы_лофт'
IMG=OUT/'images'
IMG.mkdir(parents=True,exist_ok=True)
refs=json.loads((ROOT/'_work/selected_v2.json').read_text(encoding='utf-8'))
def get(r):
    path=IMG/(r['id']+'.jpg')
    try:
        if not path.exists():
            resp=requests.get(r['image_url'],headers={'User-Agent':'Mozilla/5.0'},timeout=45)
            resp.raise_for_status()
            im=Image.open(io.BytesIO(resp.content))
            im=ImageOps.exif_transpose(im).convert('RGB')
            im.thumbnail((1800,1800))
            im.save(path,quality=91)
        im=Image.open(path)
        print(r['id'],r['group'],im.size,flush=True)
        r['file']='images/'+r['id']+'.jpg'
        r['size']=list(im.size)
    except Exception as e:
        r['error']=str(e)
        print('ERROR',r['id'],str(e),flush=True)
    return r
with ThreadPoolExecutor(max_workers=8) as ex:
    refs=list(ex.map(get,refs))
(OUT/'sources.json').write_text(json.dumps(refs,ensure_ascii=False,indent=2),encoding='utf-8')
canvas=Image.new('RGB',(1400,7*235),'#e5e3df')
draw=ImageDraw.Draw(canvas)
font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',18)
for i,r in enumerate(refs):
    x=(i%4)*350;y=(i//4)*235
    if 'file' in r:
        im=Image.open(OUT/r['file']);im.thumbnail((330,195))
        canvas.paste(im,(x+(350-im.width)//2,y+26+(195-im.height)//2))
    draw.text((x+10,y+5),r['id']+' / '+r['group'],font=font,fill='black')
canvas.save(ROOT/'_work/contact_sheet.jpg',quality=90)
