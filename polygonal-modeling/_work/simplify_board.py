from pathlib import Path
import io, json, shutil
from zipfile import ZipFile, ZIP_DEFLATED
from PIL import Image, ImageDraw
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from docx import Document
from docx.shared import Cm, Inches, Pt, RGBColor
from docx.oxml import OxmlElement
import pymupdf

ROOT=Path(r'D:\polyg')
OUT=ROOT/'Референсы_лофт'
WORK=ROOT/'_work'
META=WORK/'reference_metadata'
META.mkdir(exist_ok=True)
refs=json.loads(((OUT/'sources.json') if (OUT/'sources.json').exists() else META/'sources.json').read_text(encoding='utf-8'))
PAGES=[
    [('Гостиная',[0,1]),('Кухня-столовая',[2,3])],
    [('Выходная дверь',[4,5])],
    [('Телевизор / экран',[6,7])],
    [('Сейф с кодовым замком',[8,9]),('Ключ от выходной двери',[10,11])],
    [('Окно',[12,13])],
    [('Диван',[14,15]),('Журнальный стол',[16,17]),('Тумба',[18,19])],
    [('Настенные часы',[20,21]),('Растение в кашпо',[22,23])],
    [('Потолочный подвес',[24,25]),('Напольный торшер',[26,27])],
]
pdfmetrics.registerFont(TTFont('UI-Bold','C:/Windows/Fonts/segoeuib.ttf'))
W,H=595.276,841.89
pdf=canvas.Canvas(str(OUT/'Доска_референсов_Квартира_лофт.pdf'),pagesize=(W,H))
pdf.setTitle('Квартира-лофт — референсы')
pdf.setAuthor('')
for groups in PAGES:
    pdf.setFillColor(HexColor('#F3F0E9'));pdf.rect(0,0,W,H,fill=1,stroke=0)
    margin=36;gap=16;group_gap=25
    group_h=(H-2*margin-(len(groups)-1)*group_gap)/len(groups)
    for row,(name,ids) in enumerate(groups):
        top=margin+row*(group_h+group_gap)
        pdf.setFillColor(HexColor('#252729'));pdf.setFont('UI-Bold',21 if len(groups)==1 else 18)
        pdf.drawString(margin,H-top-19,name)
        image_y=top+38;image_h=group_h-38;image_w=(W-2*margin-gap)/2
        for col,idx in enumerate(ids):
            x=margin+col*(image_w+gap)
            pdf.setFillColor(HexColor('#FFFFFF'))
            pdf.roundRect(x,H-image_y-image_h,image_w,image_h,5,fill=1,stroke=0)
            path=OUT/refs[idx]['file']
            with Image.open(path) as im:iw,ih=im.size
            scale=min((image_w-16)/iw,(image_h-16)/ih)
            dw,dh=iw*scale,ih*scale
            pdf.drawImage(str(path),x+(image_w-dw)/2,H-image_y-(image_h+dh)/2,width=dw,height=dh)
    pdf.showPage()
pdf.save()

doc=Document()
section=doc.sections[0]
section.page_width=Cm(21);section.page_height=Cm(29.7)
section.top_margin=Cm(1.2);section.bottom_margin=Cm(1.2)
section.left_margin=Cm(1.3);section.right_margin=Cm(1.3)
normal=doc.styles['Normal'];normal.font.name='Segoe UI';normal.font.size=Pt(9)
normal.paragraph_format.space_after=Pt(0)
normal.paragraph_format.space_before=Pt(0)
normal.paragraph_format.line_spacing=1
heading=doc.styles['Heading 1'];heading.font.name='Segoe UI';heading.font.size=Pt(20)
heading.font.color.rgb=RGBColor.from_string('252729')
heading.paragraph_format.space_before=Pt(0);heading.paragraph_format.space_after=Pt(8)
doc.core_properties.title='Квартира-лофт — референсы'
doc.core_properties.author=''

def fitted(path,w,h):
    im=Image.open(path).convert('RGB');im.thumbnail((int(w*170),int(h*170)))
    bg=Image.new('RGB',(int(w*170),int(h*170)),'white')
    bg.paste(im,((bg.width-im.width)//2,(bg.height-im.height)//2))
    stream=io.BytesIO();bg.save(stream,format='JPEG',quality=92);stream.seek(0)
    return stream

for page,groups in enumerate(PAGES):
    if page:doc.add_page_break()
    image_h={1:8.8,2:4.35,3:2.65}[len(groups)]
    for group_i,(name,ids) in enumerate(groups):
        if group_i:
            p=doc.add_paragraph();p.paragraph_format.space_after=Pt(6)
            p.paragraph_format.line_spacing=Pt(6);p.add_run().font.size=Pt(6)
        doc.add_paragraph(name,style='Heading 1')
        table=doc.add_table(rows=1,cols=2);table.autofit=False
        for col in table.columns:col.width=Cm(9.15)
        table.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        for col,idx in enumerate(ids):
            p=table.cell(0,col).paragraphs[0]
            p.add_run().add_picture(fitted(OUT/refs[idx]['file'],3.4,image_h),width=Inches(3.4),height=Inches(image_h))
doc.save(OUT/'Доска_референсов_Квартира_лофт.docx')

# Keep working metadata outside the deliverable folder and archive.
for name in ['sources.json','Источники.csv','Исходная_сцена.png','О_подборке.txt']:
    src=OUT/name
    if src.exists():
        target=META/name
        assert target.resolve().is_relative_to(WORK.resolve())
        shutil.move(str(src),str(target))

check=pymupdf.open(OUT/'Доска_референсов_Квартира_лофт.pdf')
expected=[name for groups in PAGES for name,ids in groups]
assert len(check)==8
assert sum(len(p.get_images()) for p in check)==28
assert not any(p.get_links() for p in check)
assert '\n'.join(p.get_text().strip() for p in check).splitlines()==expected
with ZipFile(OUT/'Доска_референсов_Квартира_лофт.docx') as z:
    xml=z.read('word/document.xml').decode('utf-8')
    assert '<w:hyperlink' not in xml
    assert len([n for n in z.namelist() if n.startswith('word/media/')])==28

sheet=Image.new('RGB',(1200,4*570),'#d7d4ce')
for i,p in enumerate(check):
    pix=p.get_pixmap(matrix=pymupdf.Matrix(.65,.65))
    im=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
    sheet.paste(im,((i%3)*400,(i//3)*570))
sheet=sheet.crop((0,0,1200,3*570))
sheet.save(WORK/'simplified_overview.jpg',quality=93)
with ZipFile(ROOT/'Задание_1_Референсы_лофт.zip','w',ZIP_DEFLATED) as z:
    for p in OUT.rglob('*'):
        if p.is_file():z.write(p,p.relative_to(ROOT))
with ZipFile(ROOT/'Задание_1_Референсы_лофт.zip') as z:
    assert len(z.namelist())==30 and z.testzip() is None
print('Updated PDF and Word: 8 pages, 14 group names, 28 images, no descriptions or links. Archive: 30 files.')
