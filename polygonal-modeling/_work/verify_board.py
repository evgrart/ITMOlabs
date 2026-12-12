from pathlib import Path
import fitz,zipfile,json,hashlib
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(r'D:\polyg');OUT=ROOT/'Референсы_лофт'
pdf=fitz.open(OUT/'Доска_референсов_Квартира_лофт.pdf')
print('PDF pages:',len(pdf))
links=[x for p in pdf for x in p.get_links() if 'uri' in x]
print('PDF source links:',len(links))
assert len(pdf)==9 and len(links)==28
assert all(p.get_text().strip() for p in pdf)
for n in [0,1,4,6,8]:
    pdf[n].get_pixmap(matrix=fitz.Matrix(1.5,1.5)).save(ROOT/f'_work/preview_{n+1:02d}.png')
thumbs=Image.new('RGB',(3*400,3*590),'#d7d4ce')
draw=ImageDraw.Draw(thumbs)
for n,p in enumerate(pdf):
    pix=p.get_pixmap(matrix=fitz.Matrix(.65,.65))
    im=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
    im.thumbnail((385,550))
    x=(n%3)*400;y=(n//3)*590
    thumbs.paste(im,(x,y));draw.text((x+10,y+555),str(n+1),fill='black')
thumbs.save(ROOT/'_work/pdf_overview.jpg',quality=94)
z=zipfile.ZipFile(OUT/'Доска_референсов_Квартира_лофт.docx')
media=[n for n in z.namelist() if n.startswith('word/media/')]
rels=z.read('word/_rels/document.xml.rels').decode('utf-8')
print('DOCX embedded images:',len(media),'source links:',rels.count('/hyperlink'))
assert len(media)==29 and rels.count('/hyperlink')==28
refs=json.loads((OUT/'sources.json').read_text(encoding='utf-8'))
digests=[hashlib.sha256((OUT/r['file']).read_bytes()).hexdigest() for r in refs]
assert len(set(digests))==28
print('28 unique local images verified; all outputs present.')
