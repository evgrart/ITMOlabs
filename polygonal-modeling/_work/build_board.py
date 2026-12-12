from pathlib import Path
from urllib.parse import urlparse
import json, csv, shutil, io, math
from PIL import Image, ImageOps
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor, Color
from reportlab.lib.utils import ImageReader
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT

ROOT=Path(r'D:\polyg')
OUT=ROOT/'Референсы_лофт'
refs=json.loads((OUT/'sources.json').read_text(encoding='utf-8'))
assert len(refs)==28 and all('file' in r and 'error' not in r for r in refs)
TEXTS=[
('Гостиная','01. Кирпич и крупное окно','Композиция зоны отдыха: диван напротив экрана, тёмная оконная рама и деревянный пол.'),
('Гостиная','02. Тёплый жилой лофт','Сочетание кирпича, кожи и дерева; мягкая мебель делает промышленную оболочку уютнее.'),
('Кухня-столовая','03. Дерево и чёрные фасады','Прямые кухонные модули, открытые полки, светлый пол и рабочая поверхность из дерева.'),
('Кухня-столовая','04. Компактная тёмная кухня','Вертикальные шкафы, кирпичный фартук и небольшой стол. Ориентир для тесной комнаты.'),
('Выходная дверь','05. Горизонтальные вставки','Деревянное полотно в чёрной коробке; отдельные петли, накладки, ручка и замочная скважина.'),
('Выходная дверь','06. Вертикальный рисунок','Более спокойная альтернатива: крупные плоскости дерева, узкая ручка и тёмная рама.'),
('Телевизор / экран','07. Тонкий современный экран','Пропорция 16:9, узкая чёрная рамка, небольшой отступ корпуса от стены; тумба снизу.'),
('Телевизор / экран','08. Монтаж и выключенный экран','Чёрная стеклянная плоскость, толщина корпуса и положение на стене без подставки.'),
('Сейф с кодовым замком','09. Высокий корпус','Толстая дверца, внешние петли, цифровая клавиатура и ригели — ориентир для деталей.'),
('Сейф с кодовым замком','10. Компактный корпус','Небольшой сейф с кодовой панелью и ручкой. Этот формат удобнее разместить в тумбе.'),
('Ключ от выходной двери','11. Ключ и дверной цилиндр','Готовые ключи рядом с цилиндром: форма рабочей части, зубцы и металлический материал.'),
('Ключ от выходной двери','12. Круглая головка ключа','Заготовка Yale: головка с отверстием и продольные пазы. Зубцы взять с референса 11.'),
('Окно','13. Частая металлическая сетка','Тонкие чёрные профили и повторяющиеся прямоугольники. Для сцены использовать оконную секцию.'),
('Окно','14. Крупные ячейки','Простой рисунок переплёта, глубокий проём и деревянный подоконник; удобная форма для модели.'),
('Мебель 1 · диван','15. Диван в интерьере','Кожаная обивка тёплого оттенка, широкие подлокотники и низкая посадка; пример масштаба в комнате.'),
('Мебель 1 · диван','16. Форма на чистом фоне','Прямой трёхместный диван: отдельные подушки, швы, тонкие тёмные ножки и мягкие скругления.'),
('Мебель 2 · журнальный стол','17. Массивный каркас','Толстая деревянная столешница и прямоугольная рама из чёрной трубы; детали легко разделить.'),
('Мебель 2 · журнальный стол','18. Тонкий каркас','Облегчённая версия: узкий металлический профиль, светлое дерево и открытая нижняя часть.'),
('Мебель 3 · тумба','19. Закрытое хранение','Деревянные дверцы и ящики в тёмном каркасе. Можно адаптировать как длинную тумбу под экран.'),
('Мебель 3 · тумба','20. Тумба на ножках','Другой ритм фасадов: две дверцы и три ящика. Внутри одной секции можно разместить сейф.'),
('Декор 1 · настенные часы','21. Открытый циферблат','Тонкое металлическое кольцо, римские цифры и две стрелки. Силуэт хорошо читается на кирпиче.'),
('Декор 1 · настенные часы','22. Плотный рисунок цифр','Альтернатива с более широким ободом и компактным центром; ориентир для толщины элементов.'),
('Декор 2 · растение в кашпо','23. Цилиндрическое кашпо','Сансевиерия: вытянутые плоские листья, зелёные полосы и серый бетонный цилиндр.'),
('Декор 2 · растение в кашпо','24. Квадратное кашпо','Более тёмная листва и кубическое кашпо; простая альтернатива для угла у окна.'),
('Свет 1 · потолочный подвес','25. Подвес на цепи','Чёрный металлический плафон с выраженными ступенями и цепным подвесом над кухней.'),
('Свет 1 · потолочный подвес','26. Плавный купол','Гладкий купол на проводе, латунная верхняя деталь и светлая внутренняя поверхность.'),
('Свет 2 · напольный торшер','27. Студийный прожектор','Тренога, поворотный плафон и тёплая внутренняя отделка. В сцену взять один торшер.'),
('Свет 2 · напольный торшер','28. Узкая тренога','Вытянутые ножки, компактный корпус и светлая отражающая чаша; другой вариант того же источника.'),
]
for r,(group,title,note) in zip(refs,TEXTS):
    r.update(group_name=group,title=title,note=note)
    r['domain']=urlparse(r['source']).netloc.removeprefix('www.')

PAGES=[
    ('01','Две комнаты','Гостиная + кухня-столовая',list(range(0,4)),
     'Общий язык: кирпич, дерево и чёрный металл. Две комнаты различаются назначением, но используют одну палитру.',
     'Для модели: сохранить существующие перегородки и проходы; оформить две основные комнаты в едином стиле.'),
    ('02','Выходная дверь','Один объект · два варианта',list(range(4,6)),
     'Дверь — финальная цель квеста. Выбираем деревянное полотно в металлической коробке с обычным замком под ключ.',
     'Для модели: отдельное полотно, коробка, ручка, петли и цилиндр. Предпочтителен вариант 06 — меньше мелких элементов.'),
    ('03','Телевизор / экран','Один объект · два референса',list(range(6,8)),
     'Настенный экран в гостиной служит визуальным центром и может показывать подсказку к кодовому замку.',
     'Для модели: корпус и экран сделать отдельными деталями. Включённому экрану назначить материал с небольшим свечением.'),
    ('04','Сейф и ключ','Два объекта · по два референса',list(range(8,12)),
     'В сейфе с цифровой клавиатурой лежит ключ от выходной двери. Компактный корпус можно спрятать в тумбе.',
     'Для модели: дверца сейфа должна отделяться от корпуса; ключ — отдельный объект. Головка по 12, рабочая часть по 11.'),
    ('05','Окно','Один объект · два варианта',list(range(12,14)),
     'Прямоугольное окно с чёрным переплётом связывает интерьер с промышленной эстетикой и даёт дневной свет.',
     'Для модели: взять рисунок 14 и использовать его во внешнем оконном проёме. Рама, стекло и подоконник — отдельные детали.'),
    ('06','Три объекта мебели','Диван · журнальный стол · тумба',list(range(14,20)),
     'Для каждого предмета — отдельная пара ориентиров. Повторяем дерево и тёмный металлический каркас.',
     'Для модели: диван напротив экрана, стол перед диваном, тумба под экраном. Сейф разместить в закрытой секции тумбы.'),
    ('07','Два объекта декора','Настенные часы + растение в кашпо',list(range(20,24)),
     'Круглые часы добавляют графику, растение — цвет и живой силуэт. Кашпо входит в один декоративный объект с растением.',
     'Для модели: часы на свободной стене, растение у окна. Для листьев достаточно нескольких разных форм с небольшим изгибом.'),
    ('08','Два источника света','Потолочный подвес + напольный торшер',list(range(24,28)),
     'Подвес освещает кухню, торшер — зону отдыха. Это два самостоятельных искусственных источника, окно в их число не входит.',
     'Для модели: выбрать по одному варианту каждого светильника. Добавить свет внутрь плафонов; ориентир по цвету — тёплый 2700–3000 K.'),
]

# PDF: vector text, embedded reference images, clickable source links.
pdfmetrics.registerFont(TTFont('UI','C:/Windows/Fonts/segoeui.ttf'))
pdfmetrics.registerFont(TTFont('UI-Bold','C:/Windows/Fonts/segoeuib.ttf'))
pdfmetrics.registerFont(TTFont('UI-Light','C:/Windows/Fonts/segoeuil.ttf'))
W,H=595.276,841.89
BG='#F3F0E9';INK='#252729';MUTED='#66665F';ACCENT='#A45C3F';LINE='#D9D4CA'
pdfpath=OUT/'Доска_референсов_Квартира_лофт.pdf'
c=canvas.Canvas(str(pdfpath),pagesize=(W,H))
c.setTitle('Квартира-лофт — доска референсов / Задание 1')
c.setAuthor('Учебный проект')

def box(x,y,w,h,color,radius=0):
    c.setFillColor(HexColor(color))
    if radius:c.roundRect(x,H-y-h,w,h,radius,fill=1,stroke=0)
    else:c.rect(x,H-y-h,w,h,fill=1,stroke=0)

def text(s,x,y,size=10,font='UI',color=INK):
    c.setFillColor(HexColor(color));c.setFont(font,size);c.drawString(x,H-y-size*.82,s)

def wrap(s,width,size=10,font='UI'):
    lines=[];line=''
    for word in s.split():
        trial=(line+' '+word).strip()
        if pdfmetrics.stringWidth(trial,font,size)>width and line:lines.append(line);line=word
        else:line=trial
    if line:lines.append(line)
    return lines

def para(s,x,y,width,size=10,leading=14,font='UI',color=INK):
    lines=wrap(s,width,size,font)
    for i,line in enumerate(lines):text(line,x,y+i*leading,size,font,color)
    return len(lines)*leading

def photo(path,x,y,w,h,background='#FFFFFF'):
    box(x,y,w,h,background)
    im=Image.open(path).convert('RGB');iw,ih=im.size
    scale=min(w/iw,h/ih);dw,dh=iw*scale,ih*scale
    c.drawImage(str(path),x+(w-dw)/2,H-y-(h+dh)/2,width=dw,height=dh,mask='auto')

def base(page):
    box(0,0,W,H,BG)
    text('КВАРТИРА-ЛОФТ / ЗАПЕРТАЯ ДВЕРЬ',36,23,8,'UI-Bold',MUTED)
    box(36,805,W-72,.7,LINE)
    text('ЗАДАНИЕ 1  ·  ДОСКА РЕФЕРЕНСОВ',36,817,7,'UI',MUTED)
    c.setFont('UI',8);c.setFillColor(HexColor(MUTED));c.drawRightString(W-36,H-824,f'{page:02d} / 09')

base(1)
text('КВАРТИРА',34,65,46,'UI-Light')
text('ЛОФТ',34,112,60,'UI-Bold')
box(38,187,44,3,ACCENT)
text('Сценарий «Запертая дверь»',38,206,18,'UI')
para('Две комнаты, одна история: найти подсказку на экране, открыть сейф и забрать ключ от выходной двери.',38,238,W-76,11,16)
photo(ROOT/'_work/scene_overview.png',36,291,W-72,292,'#DEDEDA')
text('ОСНОВА ПРОЕКТА',38,598,8,'UI-Bold',ACCENT)
para('Исходный блокинг из файла «Комнаты_артема.blend». Для проработки выбраны гостиная и кухня-столовая; готовая планировка служит основой будущей модели.',38,617,W-76,10,14)
palette=[('Уголь','#252729'),('Кирпич','#9B5640'),('Дерево','#A77A50'),('Бетон','#B5B3AD'),('Штукатурка','#EAE4D9')]
for i,(name,color) in enumerate(palette):
    x=38+i*105
    box(x,684,97,32,color)
    text(name,x,723,8,'UI-Bold');text(color,x,737,7,'UI',MUTED)
text('28 ИЗОБРАЖЕНИЙ  /  14 ГРУПП  /  2 РЕФЕРЕНСА НА КАЖДЫЙ ОБЪЕКТ',38,777,8,'UI-Bold',ACCENT)
c.showPage()

for page,(num,title,subtitle,ids,intro,decision) in enumerate(PAGES,2):
    base(page)
    text(num,36,59,12,'UI-Bold',ACCENT)
    text(title,70,52,25,'UI-Bold')
    text(subtitle,36,91,10,'UI',MUTED)
    para(intro,36,115,W-72,10,14)
    n=len(ids);rows=1 if n==2 else 2 if n==4 else 3
    gap=14;cardw=(W-72-gap)/2
    top=166;bottom=704;cardh=(bottom-top-(rows-1)*gap)/rows
    for k,idx in enumerate(ids):
        r=refs[idx];x=36+(k%2)*(cardw+gap);y=top+(k//2)*(cardh+gap)
        box(x,y,cardw,cardh,'#FFFFFF',5)
        tag=r['group_name'].upper()
        text(tag,x+10,y+9,7.2,'UI-Bold',ACCENT)
        imageh=cardh-91
        photo(OUT/r['file'],x+8,y+27,cardw-16,imageh)
        titley=y+31+imageh
        text(r['title'],x+10,titley,8.8,'UI-Bold')
        # Notes are kept short enough for three lines on the smallest cards.
        note_lines=wrap(r['note'],cardw-20,8.0)
        assert len(note_lines)<=3,(r['id'],note_lines)
        para(r['note'],x+10,titley+16,cardw-20,8.0,10)
        source_y=y+cardh-13
        label='Источник: '+r['domain']+'  ↗'
        text(label,x+10,source_y,7.2,'UI',MUTED)
        c.linkURL(r['source'],(x+8,H-source_y-11,x+cardw-8,H-source_y+2),relative=0,thickness=0)
    box(36,723,W-72,63,'#E6E0D5',5)
    para(decision,49,735,W-98,9,13)
    c.showPage()
c.save()

# Editable Word document with the same grouping and all images embedded.
doc=Document()
section=doc.sections[0]
section.page_width=Cm(21);section.page_height=Cm(29.7)
section.top_margin=Cm(1.25);section.bottom_margin=Cm(1.25)
section.left_margin=Cm(1.4);section.right_margin=Cm(1.4)
section.header_distance=Cm(.45);section.footer_distance=Cm(.45)
normal=doc.styles['Normal'];normal.font.name='Segoe UI';normal.font.size=Pt(9)
normal.paragraph_format.space_after=Pt(4)
normal.paragraph_format.line_spacing=1.05
for st in ['Title','Heading 1','Heading 2']:
    doc.styles[st].font.name='Segoe UI'
    doc.styles[st].font.color.rgb=RGBColor.from_string('252729')
doc.styles['Title'].font.size=Pt(36)
doc.styles['Heading 1'].font.size=Pt(23)
doc.styles['Heading 1'].paragraph_format.space_before=Pt(0)
doc.styles['Heading 1'].paragraph_format.space_after=Pt(7)
hp=section.header.paragraphs[0]
hr=hp.add_run('КВАРТИРА-ЛОФТ / ЗАПЕРТАЯ ДВЕРЬ');hr.font.size=Pt(7);hr.font.color.rgb=RGBColor.from_string('66665F')
fp=section.footer.paragraphs[0]
fp.add_run('ЗАДАНИЕ 1 · ДОСКА РЕФЕРЕНСОВ                                      ')
fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');fp._p.append(fld)
for run in fp.runs:run.font.size=Pt(7)

def link(p,label,url):
    rel=p.part.relate_to(url,RT.HYPERLINK,is_external=True)
    el=OxmlElement('w:hyperlink');el.set(qn('r:id'),rel)
    run=OxmlElement('w:r');props=OxmlElement('w:rPr')
    color=OxmlElement('w:color');color.set(qn('w:val'),'A45C3F');props.append(color)
    size=OxmlElement('w:sz');size.set(qn('w:val'),'15');props.append(size)
    run.append(props);t=OxmlElement('w:t');t.text=label;run.append(t);el.append(run);p._p.append(el)

def fitted(path,w,h):
    im=Image.open(path).convert('RGB');im.thumbnail((int(w*200),int(h*200)))
    dst=Image.new('RGB',(int(w*200),int(h*200)),'white')
    dst.paste(im,((dst.width-im.width)//2,(dst.height-im.height)//2))
    stream=io.BytesIO();dst.save(stream,format='JPEG',quality=91);stream.seek(0)
    return stream

doc.add_paragraph('КВАРТИРА-ЛОФТ',style='Title')
doc.add_paragraph('Сценарий «Запертая дверь»',style='Subtitle')
doc.add_paragraph('Задание 1 · Доска референсов для моделирования')
doc.add_paragraph('Тематика: жилой интерьер в стиле лофт с элементами небольшого квеста. Две основные комнаты — гостиная и кухня-столовая. Визуальная основа: кирпич, тёплое дерево, чёрный металл и кожаная мебель.')
doc.add_picture(str(ROOT/'_work/scene_overview.png'),width=Cm(18.0))
doc.add_paragraph('Исходный блокинг из файла «Комнаты_артема.blend». Планировка служит основой для дальнейшей детализации; референсы задают материалы, формы и характер предметов.')
doc.add_paragraph('Сценарий: подсказка на экране → кодовый замок сейфа → ключ → выходная дверь.')
doc.add_paragraph('Палитра: уголь #252729 · кирпич #9B5640 · дерево #A77A50 · бетон #B5B3AD · штукатурка #EAE4D9.')
doc.add_paragraph('28 изображений · 14 групп · по 2 референса для каждой комнаты и каждого объекта. Под изображениями размещены активные ссылки на источники.')
for num,title,subtitle,ids,intro,decision in PAGES:
    doc.add_page_break()
    doc.add_paragraph(num+' / '+title,style='Heading 1')
    p=doc.add_paragraph(subtitle);p.runs[0].bold=True
    doc.add_paragraph(intro)
    rows=math.ceil(len(ids)/2);table=doc.add_table(rows=rows,cols=2);table.autofit=False
    for col in table.columns:col.width=Cm(9.0)
    pic_h=4.7 if len(ids)==2 else 2.55 if len(ids)==4 else 1.43
    for k,idx in enumerate(ids):
        r=refs[idx];cell=table.cell(k//2,k%2)
        tcPr=cell._tc.get_or_add_tcPr()
        margins=OxmlElement('w:tcMar')
        for side in ['top','left','bottom','right']:
            e=OxmlElement('w:'+side);e.set(qn('w:w'),'75');e.set(qn('w:type'),'dxa');margins.append(e)
        tcPr.append(margins)
        trPr=cell._tc.getparent().get_or_add_trPr();trPr.append(OxmlElement('w:cantSplit'))
        p=cell.paragraphs[0];p.paragraph_format.space_after=Pt(3)
        rr=p.add_run(r['group_name'].upper());rr.bold=True;rr.font.size=Pt(8);rr.font.color.rgb=RGBColor.from_string('A45C3F')
        p=cell.add_paragraph();p.paragraph_format.space_after=Pt(2)
        p.add_run().add_picture(fitted(OUT/r['file'],3.33,pic_h),width=Inches(3.33),height=Inches(pic_h))
        p=cell.add_paragraph();p.paragraph_format.space_after=Pt(2)
        rr=p.add_run(r['title']);rr.bold=True;rr.font.size=Pt(9)
        p=cell.add_paragraph(r['note']);p.paragraph_format.space_after=Pt(2)
        for rr in p.runs:rr.font.size=Pt(8)
        p=cell.add_paragraph();p.paragraph_format.space_after=Pt(5)
        link(p,'Источник: '+r['domain'],r['source'])
    p=doc.add_paragraph(decision)
    p.paragraph_format.space_before=Pt(9)
    for rr in p.runs:rr.font.size=Pt(9);rr.italic=True
doc.save(OUT/'Доска_референсов_Квартира_лофт.docx')

(OUT/'sources.json').write_text(json.dumps(refs,ensure_ascii=False,indent=2),encoding='utf-8')
with (OUT/'Источники.csv').open('w',encoding='utf-8-sig',newline='') as f:
    wr=csv.writer(f,delimiter=';');wr.writerow(['№','Группа','Референс','Что использовать','Страница источника','Ссылка на изображение','Файл'])
    for r in refs:wr.writerow([r['id'],r['group_name'],r['title'],r['note'],r['source'],r['image_url'],r['file']])
shutil.copy2(ROOT/'_work/scene_overview.png',OUT/'Исходная_сцена.png')
(OUT/'О_подборке.txt').write_text('КВАРТИРА-ЛОФТ — СЦЕНАРИЙ «ЗАПЕРТАЯ ДВЕРЬ»\n\nОсновной документ: Доска_референсов_Квартира_лофт.pdf\nРедактируемая версия: Доска_референсов_Квартира_лофт.docx\n\nВ подборке 28 различных изображений: по 2 для каждой из 14 групп.\n1. Две комнаты: гостиная и кухня-столовая — 4 изображения.\n2. Выходная дверь — 2.\n3. Телевизор / экран — 2.\n4. Сейф с кодовым замком и ключ от двери — 4.\n5. Окно — 2.\n6. Три предмета мебели: диван, журнальный стол, тумба — 6.\n7. Два предмета декора: настенные часы, растение в кашпо — 4.\n8. Два источника света: потолочный подвес и напольный торшер — 4.\n\nОкно не входит в число двух искусственных источников света. Из каждой пары выбирается один вариант или сочетание характерных деталей.\n\nПод каждым референсом есть ссылка на страницу источника. Полный список ссылок и заметок — в Источники.csv, локальные копии изображений — в images.\n\nИсходная сцена просмотрена в Blender 5.2.2. Файл Комнаты_артема.blend сохранён без изменений.\nИзображения собраны из интерьерных проектов, каталогов и Pinterest для учебной доски референсов; авторство принадлежит соответствующим правообладателям.\n',encoding='utf-8')
print('Created PDF, DOCX, CSV and 28 embedded references successfully.')
