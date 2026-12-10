"""Update the Use Case tables in the edited Word report and refresh its contents."""

import argparse
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image
import pymupdf

from revision_content import (ACTORS, CATALOG, FR_HEADERS, FR_INTRO, RELATIONSHIPS,
                              coverage_summary, scenario_rows, specifications)

COURSEWORK = Path(__file__).resolve().parents[1] / 'coursework'
REPORT = COURSEWORK / 'requirements_specification.docx'
CASES_TITLE = 'Спецификации вариантов использования'
NFR_SOURCE = COURSEWORK/'sources'/'06_nonfunctional_requirements.md'
NFR_SCOPE = 'Область применения и условия приёмки'


def markdown_rows(source, prefix):
    return [tuple(cell.strip() for cell in line.strip('|').split('|'))
            for line in source.splitlines() if line.startswith(f'| {prefix}')]


def compact(paragraph, size=9, bold=False, keep=False):
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(0)
    fmt.first_line_indent = Cm(0)
    fmt.line_spacing = Pt(size + 1.6)
    fmt.keep_with_next = keep
    for run in paragraph.runs:
        run.font.size = Pt(size)
        run.font.bold = bold


def cell_text(cell, value, size, bold=False, keep=False, fill=None):
    cell.text = value
    compact(cell.paragraphs[0], size, bold, keep)
    if fill:
        shade = OxmlElement('w:shd')
        shade.set(qn('w:fill'), fill)
        cell._tc.get_or_add_tcPr().append(shade)


def new_table(doc, anchor, widths):
    table = doc.add_table(rows=0, cols=len(widths), style='Table Grid')
    table.autofit = False
    for column, width in zip(table.columns, widths, strict=True):
        column.width = Cm(width)
    margin = OxmlElement('w:tblCellMar')
    for side, twips in [('top', 15), ('bottom', 15), ('left', 65), ('right', 65)]:
        edge = OxmlElement(f'w:{side}')
        edge.set(qn('w:w'), str(twips))
        edge.set(qn('w:type'), 'dxa')
        margin.append(edge)
    table._tbl.tblPr.append(margin)
    anchor._p.addprevious(table._tbl)
    return table


def new_row(table, widths):
    row = table.add_row()
    row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
    for cell, width in zip(row.cells, widths, strict=True):
        cell.width = Cm(width)
    return row


def grid(doc, anchor, widths, headers, records, size=9):
    table = new_table(doc, anchor, widths)
    header = new_row(table, widths)
    header._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
    for cell, value in zip(header.cells, headers, strict=True):
        cell_text(cell, value, size, bold=True, keep=True, fill='E5EEF6')
    for values in records:
        row = new_row(table, widths)
        for cell, value in zip(row.cells, values, strict=True):
            cell_text(cell, value, size)


def scenario_table(doc, anchor, spec):
    widths = (2.85, 5.2, 8.95)
    table = new_table(doc, anchor, widths)
    section_colors = {'title':'D2E3F2', 'section':'E5EEF6', 'branch':'F1F5F9', 'columns':'F1F5F9'}
    for kind, values in scenario_rows(spec):
        row = new_row(table, widths)
        if len(values) == 1:
            first = row.cells[0].merge(row.cells[2])
            cells = (first,)
        elif len(values) == 2:
            first, second, third = row.cells
            cells = (first, second.merge(third))
        else:
            cells = row.cells
        if kind == 'title':
            row._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
        for i, (cell, value) in enumerate(zip(cells, values, strict=True)):
            emphasize = kind in section_colors or (kind == 'field' and i == 0)
            keep = kind in section_colors or (kind == 'field' and values[0] != 'Постусловия')
            cell_text(cell, value, 9.5 if kind == 'title' else 8.8, emphasize, keep, section_colors.get(kind))
    compact(anchor.insert_paragraph_before(), size=4)


def remove_between(first, last):
    node = first._p.getnext()
    while node is not last._p:
        current, node = node, node.getnext()
        current.getparent().remove(current)


def next_section(paragraph, paragraphs):
    return next(candidate for candidate in paragraphs[paragraphs.index(paragraph)+1:]
                if candidate._p.xpath('./w:pPr/w:sectPr'))


def add_page_field(paragraph, target, number):
    start = OxmlElement('w:fldChar')
    start.set(qn('w:fldCharType'), 'begin')
    paragraph.add_run()._r.append(start)
    instruction = OxmlElement('w:instrText')
    instruction.set(qn('xml:space'), 'preserve')
    instruction.text = f' PAGEREF {target} \\h '
    paragraph.add_run()._r.append(instruction)
    separate = OxmlElement('w:fldChar')
    separate.set(qn('w:fldCharType'), 'separate')
    paragraph.add_run()._r.append(separate)
    paragraph.add_run(str(number)).font.size = Pt(9.5)
    end = OxmlElement('w:fldChar')
    end.set(qn('w:fldCharType'), 'end')
    paragraph.add_run()._r.append(end)


def update_contents(doc, pages):
    by_name = {p.text.strip():p for p in doc.paragraphs if p.style.name == 'Heading 1'}
    contents_page = by_name['Содержание']
    intro = by_name['Введение и границы проекта']
    break_node = next(p for p in doc.paragraphs if p._p.getnext() is intro._p)
    remove_between(contents_page, break_node)
    for i, heading in enumerate((p for p in doc.paragraphs if p.style.name in ('Heading 1','Heading 2')
                                and p._p is not contents_page._p), 700):
        # Clear the bookmarks created by the previous contents pass.
        for marker in heading._p.xpath('./w:bookmarkStart | ./w:bookmarkEnd'):
            heading._p.remove(marker)
        title = ' '.join(heading.text.split())
        target = f'CourseworkToc{i}'
        start = OxmlElement('w:bookmarkStart')
        start.set(qn('w:id'), str(i))
        start.set(qn('w:name'), target)
        heading._p.insert(1, start)
        end = OxmlElement('w:bookmarkEnd')
        end.set(qn('w:id'), str(i))
        heading._p.append(end)
        entry = break_node.insert_paragraph_before()
        level_one = heading.style.name == 'Heading 1'
        fmt = entry.paragraph_format
        fmt.space_before = Pt(2 if level_one else 0)
        fmt.space_after = Pt(1)
        fmt.line_spacing = Pt(12)
        fmt.first_line_indent = Cm(0)
        fmt.left_indent = Cm(0 if level_one else 0.45)
        fmt.tab_stops.add_tab_stop(Cm(16.7), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        hyperlink = OxmlElement('w:hyperlink')
        hyperlink.set(qn('w:anchor'), target)
        entry._p.append(hyperlink)
        run = entry.add_run(title)
        run.font.size = Pt(9.5)
        run.font.color.rgb = RGBColor.from_string('182B41')
        run.bold = level_one
        hyperlink.append(run._r)
        entry.add_run('\t').font.size = Pt(9.5)
        add_page_field(entry, target, pages.get(title, 0))


def pair_architecture_figures(doc):
    paragraphs = doc.paragraphs
    captions = {p.text:p for p in paragraphs if p.style.name == 'Caption'}
    first = captions.get('C1. Контекст агрегатора')
    second = captions.get('C2. Контейнеры и интеграции')
    if first is None or second is None:
        return
    # These figures use adjacent A3 sections with the same page geometry.
    widths = (24, 15)
    table = new_table(doc, second, widths)
    table.style = 'Normal Table'
    row = new_row(table, widths)
    for cell, caption, size in zip(row.cells, (first, second), (23.3,14.4), strict=True):
        picture = paragraphs[paragraphs.index(caption)-1]
        inline = picture._p.xpath('.//wp:inline')[0]
        outer = inline.xpath('./wp:extent')[0]
        width = Cm(size)
        height = round(width*int(outer.get('cy'))/int(outer.get('cx')))
        for extent in inline.xpath('./wp:extent | .//a:xfrm/a:ext'):
            extent.set('cx', str(width))
            extent.set('cy', str(height))
        picture.paragraph_format.space_before = Pt(0)
        picture.paragraph_format.space_after = Pt(2)
        picture.alignment = WD_ALIGN_PARAGRAPH.CENTER
        empty = cell.paragraphs[0]._p
        empty.addprevious(picture._p)
        empty.getparent().remove(empty)
        label = cell.add_paragraph(caption.text, style='Caption')
        compact(label, 9.5, True)
        label.alignment = WD_ALIGN_PARAGRAPH.CENTER
    first._p.getparent().remove(first._p)
    second.clear()
    compact(second, 5)


def compact_architecture_text(doc, title):
    paragraphs = doc.paragraphs
    start = next(i for i, p in enumerate(paragraphs) if p._p is title._p)
    for paragraph in paragraphs[start+1:]:
        section_end = bool(paragraph._p.xpath('./w:pPr/w:sectPr'))
        fmt = paragraph.paragraph_format
        if paragraph.style.name == 'Heading 2':
            fmt.space_before = Pt(7)
            fmt.space_after = Pt(3)
            fmt.keep_with_next = True
        elif not paragraph.text.strip() and not section_end:
            paragraph._p.getparent().remove(paragraph._p)
        else:
            fmt.space_before = Pt(0)
            fmt.space_after = Pt(2)
            fmt.line_spacing = Pt(12)
            for run in paragraph.runs:
                run.font.size = Pt(10.5)
        if section_end:
            break


def place_review_intro_with_diagram(doc, heading):
    paragraphs = doc.paragraphs
    index = next(i for i, p in enumerate(paragraphs) if p._p is heading._p)
    goal = paragraphs[index+1]
    old_break = goal._p.xpath('./w:pPr/w:sectPr')
    caption = next((p for p in paragraphs if p.style.name == 'Caption'
                    and p.text == 'Публикация отзыва с модерацией — TO-BE'), None)
    if not old_break or caption is None:
        return
    # Keep the heading and short introduction on the A3 page with the model.
    goal._p.get_or_add_pPr().remove(old_break[0])
    goal._p.get_or_add_pPr().append(caption._p.xpath('./w:pPr/w:sectPr')[0])
    caption._p.addnext(goal._p)
    caption._p.addnext(heading._p)
    caption._p.getparent().remove(caption._p)


def sync_acceptance(doc, headings):
    source = NFR_SOURCE.read_text(encoding='utf-8')
    nfr = markdown_rows(source, 'NFR-')
    intro = headings['Итерация 5. Нефункциональные требования']
    common = headings['Общие требования']
    privacy = headings['Классификация и обработка персональных данных']
    web = headings['Веб-клиент']
    desktop = headings['Настольный клиент']
    glossary = headings['Глоссарий']
    scope = source.split(f'## {NFR_SCOPE}\n\n',1)[1].split('\n\n## Общие требования',1)[0]
    remove_between(intro, common)
    for text in scope.split('\n\n'):
        paragraph = common.insert_paragraph_before(text)
        compact(paragraph, 9.5)
        paragraph.paragraph_format.space_after = Pt(3)
    for first, last, prefix in ((common, privacy, 'NFR-C'), (web, desktop, 'NFR-WEB'), (desktop, glossary, 'NFR-DSK')):
        remove_between(first, last)
        grid(doc, last, (2.05,2.36,6.31,6.28), ('ID','Категория','Требование','Проверка'),
             [row for row in nfr if row[0].startswith(prefix)], size=8.5)
    for paragraph in doc.paragraphs:
        for run in paragraph.runs:
            if 'Для пилота требования NFR-C16–C18' in run.text:
                run.text = run.text.replace('NFR-C16–C18', 'NFR-C16–C19')

    business = markdown_rows((COURSEWORK.parent/'business_requirements.md').read_text(encoding='utf-8'), 'BR-')
    by_id = {row[0]:row for row in business}
    for table in doc.tables:
        for row in table.rows:
            identifier = row.cells[0].text
            if identifier != 'BR-02':
                continue
            for cell, value in zip(row.cells[1:], by_id[identifier][1:], strict=True):
                paragraph = cell.paragraphs[0]
                paragraph.runs[0].text = value.replace('**','')
                for run in paragraph.runs[1:]:
                    run.text = ''


def update_report(source, output, page_map=None):
    doc = Document(source)
    paragraphs = doc.paragraphs
    headings = {p.text.strip():p for p in paragraphs if p.style.name in ('Heading 1', 'Heading 2')}
    actors = headings['Акторы и граница системы']
    before_picture = next_section(actors, paragraphs)
    remove_between(actors, before_picture)
    before_picture.clear()
    grid(doc, before_picture, (4.45,12.55), ('Актор','Участие в сценариях'), ACTORS, size=9.5)
    relations = before_picture.insert_paragraph_before(RELATIONSHIPS)
    compact(relations, 9.5)
    relations.paragraph_format.space_before = Pt(6)

    catalog = headings['Каталог вариантов использования']
    after_catalog = headings.get(CASES_TITLE) or next_section(catalog, paragraphs)
    remove_between(catalog, after_catalog)
    grid(doc, after_catalog, (1.45,4.0,5.3,6.25), ('ID','Название','Акторы','Результат'), CATALOG)
    architecture = headings['Итерация 4. Архитектура и поведение системы']
    remove_between(after_catalog, architecture)
    after_catalog._p.getparent().remove(after_catalog._p)
    architecture.insert_paragraph_before(CASES_TITLE, style='Heading 2')
    cases, requirements = specifications()
    for case in cases:
        scenario_table(doc, architecture, case)
    architecture.insert_paragraph_before('Функциональные требования', style='Heading 2')
    intro = architecture.insert_paragraph_before(FR_INTRO + ' ' + coverage_summary(cases, requirements))
    compact(intro, 9)
    intro.paragraph_format.space_after = Pt(4)
    grid(doc, architecture, (1.27,7.35,1.93,6.45), FR_HEADERS, requirements, size=8.5)

    for paragraph in doc.paragraphs:
        for run in paragraph.runs:
            if ' вариантами использования и ' in run.text and ' функциональными требованиями' in run.text:
                run.text = re.sub(r'\d+ вариантами использования и \d+ функциональными требованиями',
                                  f'{len(cases)} вариантами использования и {len(requirements)} функциональными требованиями',
                                  run.text)

    # Replace the UC image at its existing relationship so the presentation can reuse it.
    image = COURSEWORK/'diagrams'/'03_use_cases.png'
    for drawing in doc._element.xpath('.//wp:anchor | .//wp:inline'):
        blip = drawing.xpath('.//a:blip')[0]
        related = doc.part.related_parts[blip.get(qn('r:embed'))]
        if str(related.partname) != '/word/media/image3.png':
            continue
        width = Cm(37)
        with Image.open(image) as data:
            height = round(width * data.height / data.width)
        for extent in drawing.xpath('./wp:extent | .//a:xfrm/a:ext'):
            extent.set('cx', str(width))
            extent.set('cy', str(height))
    compact_architecture_text(doc, architecture)
    pair_architecture_figures(doc)
    sync_acceptance(doc, headings)
    place_review_intro_with_diagram(doc, headings['Публикация отзыва с модерацией'])
    update_contents(doc, page_map or {})

    with TemporaryDirectory(dir=output.parent) as temp:
        updated = Path(temp)/'updated.docx'
        archive = Path(temp)/'archive.docx'
        doc.save(updated)
        with ZipFile(updated) as old, ZipFile(archive, 'w') as new:
            for entry in old.infolist():
                data = image.read_bytes() if entry.filename == 'word/media/image3.png' else old.read(entry)
                new.writestr(entry, data)
        archive.replace(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=REPORT)
    parser.add_argument('--output', type=Path, default=REPORT)
    parser.add_argument('--pages-from', type=Path, help='Use section pages from a preliminary PDF export as cached contents values.')
    args = parser.parse_args()
    pages = {}
    if args.pages_from:
        with pymupdf.open(args.pages_from) as pdf:
            pages = {' '.join(title.split()):page for level,title,page in pdf.get_toc() if level <= 2}
    update_report(args.source, args.output, pages)


if __name__ == '__main__':
    main()
