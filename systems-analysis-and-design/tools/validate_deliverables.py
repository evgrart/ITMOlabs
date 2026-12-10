"""Validate the reviewed scenarios, two BPMN models and document package."""
from pathlib import Path
from collections import defaultdict,deque
import re
import json
import zipfile
import xml.etree.ElementTree as E
from docx import Document
import pymupdf
from revision_content import coverage_summary, scenario_rows, specifications, step_entries
from update_use_case_report import markdown_rows
from build_architecture import DIAGRAMS

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'coursework'
NS={'b':'http://www.omg.org/spec/BPMN/20100524/MODEL'}
NODE_TYPES={'startEvent','endEvent','intermediateThrowEvent','userTask','serviceTask','sendTask','exclusiveGateway'}


def reach(initial,graph):
    seen=set(initial);q=deque(initial)
    while q:
        for n in graph[q.popleft()]:
            if n not in seen:seen.add(n);q.append(n)
    return seen


def bpmn(file):
    root=E.parse(file).getroot()
    ids=[x.attrib['id'] for x in root.iter() if 'id' in x.attrib]
    assert len(ids)==len(set(ids)),('duplicate ID',file)
    for x in root.iter():
        for k in ('sourceRef','targetRef','processRef','bpmnElement'):
            if k in x.attrib:assert x.attrib[k] in ids,(file,k,x.attrib[k])
    ps=root.findall('b:process',NS);assert len(ps)==1
    p=ps[0]
    starts=p.findall('b:startEvent',NS);ends=p.findall('b:endEvent',NS)
    assert len(starts)==len(ends)==1,('extra starts or ends',file)
    assert p.findall('b:intermediateThrowEvent',NS),('no intermediate event',file)
    nodes={x.attrib['id']:x for x in p if x.tag.rsplit('}',1)[-1] in NODE_TYPES}
    nexts=defaultdict(list);prevs=defaultdict(list)
    flows=p.findall('b:sequenceFlow',NS)
    for f in flows:
        a,b=f.attrib['sourceRef'],f.attrib['targetRef']
        assert a in nodes and b in nodes,('sequence flow leaves process',file)
        nexts[a].append(b);prevs[b].append(a)
    start=starts[0].attrib['id'];end=ends[0].attrib['id']
    assert set(nodes)<=reach([start],nexts),('unreachable nodes',file)
    assert set(nodes)<=reach([end],prevs),('nodes cannot finish',file)
    assert not prevs[start] and not nexts[end]
    for n,el in nodes.items():
        if el.tag.rsplit('}',1)[-1]=='exclusiveGateway':
            inc,out=len(prevs[n]),len(nexts[n])
            assert (inc,out) in ((1,2),(2,1)),('mixed or broken gateway',n,inc,out)
            if out==2:
                outgoing=[f for f in flows if f.attrib['sourceRef']==n]
                assert {f.attrib.get('name') for f in outgoing}=={'Да','Нет'}
                assert all(f.find('b:conditionExpression',NS) is not None for f in outgoing)
        assert not re.search(r'ошиб|тайм|недоступ|сбой',el.attrib.get('name',''),re.I),('technical error in BPMN',n)
    participants={n.attrib['id'] for n in root.findall('.//b:participant',NS)}
    for f in root.findall('.//b:messageFlow',NS):
        a,b=f.attrib['sourceRef'],f.attrib['targetRef']
        assert (a in nodes and b in participants) or (b in nodes and a in participants)
    lane_refs=[x.text for x in p.findall('.//b:flowNodeRef',NS)]
    assert set(lane_refs)==set(nodes) and len(lane_refs)==len(nodes)
    assignments = {
        ref.text: lane.attrib['id']
        for lane in p.findall('.//b:lane', NS)
        for ref in lane.findall('b:flowNodeRef', NS)
    }
    required = ({'Adjust':'VisitorLane', 'Choose':'VisitorLane', 'ReadRoute':'VisitorLane', 'Route':'SystemLane'}
                if file.stem == '02_search_process'
                else {'Moderate':'ModeratorLane', 'Reason':'ModeratorLane', 'Reject':'SystemLane'})
    assert all(assignments.get(node) == lane for node, lane in required.items()), (file, assignments)
    shapes = {x.attrib['bpmnElement']:x for x in root.iter() if x.tag.endswith('}BPMNShape')}
    for node, lane in assignments.items():
        assert shapes[lane].attrib.get('isHorizontal') == 'true'
        x, y, w, h = (float(shapes[lane][0].attrib[k]) for k in ('x','y','width','height'))
        xx, yy, ww, hh = (float(shapes[node][0].attrib[k]) for k in ('x','y','width','height'))
        assert x <= xx <= xx+ww <= x+w and y <= yy <= yy+hh <= y+h, (file, lane, node)
    if file.stem=='02_review_process':
        paths=[]
        def walk(n,path):
            assert n not in path,'review process has an unexpected loop'
            path=path+[n]
            if n==end:paths.append(path)
            else:
                for nxt in nexts[n]:walk(nxt,path)
        walk(start,[])
        assert len(paths)==2
        published=next(x for x in paths if 'Publish' in x)
        rejected=next(x for x in paths if 'Reject' in x)
        assert 'Rating' in published and 'Reason' not in published
        assert 'Reason' in rejected and 'Rating' not in rejected and 'Publish' not in rejected
        assert all('Notify' in x and 'Result' in x for x in paths)
    return dict(nodes=len(nodes),starts=1,ends=1)


def validate():
    checks=[]
    specs, requirements = specifications()
    cases = {case['id'] for case in specs}
    diagrams=sorted((OUT/'diagrams').glob('*.bpmn'))
    assert len(diagrams)==2
    model_checks={f.name:bpmn(f) for f in diagrams}
    checks.append('Two TO-BE BPMN models: one start/end each, separate XOR splits/merges, reachable nodes in the correct horizontal lanes; rejection preserves rating')
    for file in (OUT/'diagrams').glob('*.drawio'):
        cells=E.parse(file).getroot().findall('.//mxCell');ids={c.attrib['id'] for c in cells}
        assert len(ids)==len(cells)
        for c in cells:
            for attr in ('parent','source','target'):
                if attr in c.attrib:assert c.attrib[attr] in ids,(file,attr,c.attrib[attr])
        if file.stem=='03_use_cases':
            assert sum(c.attrib.get('value')=='«include»' for c in cells)==4
            assert sum(c.attrib.get('value')=='«extend»' for c in cells)==2
            assert {f'UC-{id[2:]}' for id in ids if re.fullmatch(r'UC\d+',id)} == cases
            pairs = {(c.get('source'), c.get('target')) for c in cells if c.get('edge') == '1'}
            assert {target for source,target in pairs if source=='Maps'}=={'UC06','UC11'}
            assert {target for source,target in pairs if source=='Source'}=={'UC09'}
            assert ('Visitor','UC07') in pairs
            assert ('Visitor','UC16') in pairs
        elif file.stem=='03_authentication':
            connections={(c.attrib.get('source'),c.attrib.get('target')) for c in cells if c.attrib.get('edge')=='1'}
            assert connections=={(a,uc) for a in ('Visitor','Author','Moderator','Editor','Admin') for uc in ('UC15','UC16')}
    checks.append('UML shows routing and geocoding, rating import, and all five human roles linked to login and logout')
    for file in (OUT/'diagrams').glob('*.puml'):
        text=file.read_text(encoding='utf-8')
        assert text.startswith('@startuml\n') and text.endswith('@enduml\n')
    expected = {f'FR-{i:02}' for i in range(1,len(requirements)+1)}
    case_rows = sum(len(list(step_entries(case))) for case in specs)
    assert 0 < len(requirements)-case_rows <= 10, (case_rows,len(requirements))
    assert cases=={f'UC-{i:02}' for i in range(1,17)}
    uc=(OUT/'sources/03_use_cases.md').read_text(encoding='utf-8')
    fr=(OUT/'sources/04_functional_requirements.md').read_text(encoding='utf-8')
    assert coverage_summary(specs, requirements) in fr
    action_refs=re.findall(r'FR-\d+',uc)
    fr_rows=re.findall(r'^\| (FR-\d+) \|',fr,re.M)
    assert set(action_refs)==set(fr_rows)==expected
    assert len(fr_rows)==len(requirements)
    defined = re.findall(r'^#{2,3} (UC-\d+)\. ', uc, re.M)
    covered = set(re.findall(r'^\| FR-\d+ \| .*? \| (UC-\d+),', fr, re.M))
    assert len(defined) == len(cases) and set(defined) == covered == cases
    assert not re.search(r'кнопк|нажат|экран|форм[аеуы] ввод|REST|JSON|gRPC|SQL|ClickHouse|Redis|\bAPI\b',uc,re.I)
    for c in specs:
        steps = list(step_entries(c))
        assert len({code for code,_ in steps})==len(steps)
        assert all(step['refs'] and all(f'FR-{number:02}' in expected for number in step['refs']) for _,step in steps)
        for branch in c['alternatives']:
            assert 1<=branch['anchor']<=len(c['main'])
            assert re.fullmatch('[a-z]',branch['letter'])
            assert branch['condition'] and branch['continuation']
    checks.append(f'All {case_rows} main, alternative and exception rows are traced to the {len(requirements)} functional requirements')
    nfr=(OUT/'05_iteration_5.md').read_text(encoding='utf-8')
    found=re.findall(r'^\| (NFR-(C|WEB|DSK)\d+) \|',nfr,re.M)
    assert len(found)==len(set(x[0] for x in found))==31
    assert [sum(g==kind for _,g in found) for kind in ('C','WEB','DSK')]==[19,5,7]
    checks.append('NFR: 19 common, 5 web and 7 desktop entries with verification methods')
    architecture=(OUT/'04_iteration_4.md').read_text(encoding='utf-8')
    assert re.findall(r'!\[[^]]+\]\(diagrams/(04_[^.]+)\.png\)',architecture)==list(DIAGRAMS)
    for name in DIAGRAMS:
        for suffix in ('.puml','.pdf','.png'):
            assert (OUT/'diagrams'/(name+suffix)).is_file(),(name,suffix)
        with pymupdf.open(OUT/'diagrams'/(name+'.pdf')) as diagram:
            assert len(diagram)==1 and diagram[0].get_text().strip(),name
    classes=(OUT/'diagrams/04_uml_classes.puml').read_text(encoding='utf-8')
    assert len(re.findall(r'^class ',classes,re.M))==7
    sequence=(OUT/'diagrams/04_uml_moderation_sequence.puml').read_text(encoding='utf-8')
    assert all(value in sequence for value in ('UC-04','loop ','alt ','commit()','rollback()','REJECTED','PUBLISHED'))
    checks.append('Architecture: C1/C2/C3 and UML class/sequence sources and renders present, seven classes, UC-04 branches with commit and rollback')
    doc=Document(OUT/'requirements_specification.docx')
    assert len(doc._element.xpath('.//wp:inline | .//wp:anchor')) == 3+len(DIAGRAMS)
    scenario_tables = [t for t in doc.tables if t.rows[0].cells[0].text.startswith('Название Use Case — ')]
    assert len(scenario_tables)==len(specs)
    for actual, case in zip(scenario_tables,specs,strict=True):
        rows = list(scenario_rows(case))
        assert len(actual.columns)==3 and len(actual.rows)==len(rows),case['id']
        for row, (_, expected_cells) in zip(actual.rows,rows,strict=True):
            cells = row.cells
            if len(expected_cells)==1:
                assert cells[0]._tc is cells[1]._tc is cells[2]._tc
            if len(expected_cells)==2:
                assert cells[0]._tc is not cells[1]._tc and cells[1]._tc is cells[2]._tc
            if len(expected_cells)==3:
                assert len({cell._tc for cell in cells})==3
            assert tuple(cell.text for cell in cells[:len(expected_cells)])==expected_cells,case['id']
    for marker in ('Глоссарий','Заключение',requirements[-1][0],'NFR-DSK07','152-ФЗ','Итерация 4. Архитектура'):
        assert marker in doc._element.xml
    table_rows = {row.cells[0].text.strip():[cell.text for cell in row.cells] for t in doc.tables for row in t.rows}
    assert {key for key in table_rows if re.fullmatch(r'FR-\d+', key)} == expected
    assert {key for key in table_rows if re.fullmatch(r'NFR-(?:C|WEB|DSK)\d+', key)} == {key for key, _ in found}
    assert all(table_rows[row[0]]==list(row) for row in requirements)
    assert all(table_rows[row[0]]==list(row) for row in markdown_rows(nfr, 'NFR-'))
    assert all(marker in doc._element.xml for marker in ('задержка до сервиса не более 50 мс','⌈0,95 × n⌉'))
    assert [key for key in table_rows if re.fullmatch(r'BR-\d+', key)] == ['BR-01','BR-02','BR-03']
    assert 'не более 1 часа' in table_rows['NFR-C05'][2] and table_rows['NFR-C06'][1] == 'Reliability'
    assert all(table_rows[f'NFR-C{i:02}'][1] == 'Security' for i in range(7,11))
    assert table_rows['NFR-C13'][1] == 'Security / Compliance'
    assert table_rows['NFR-C15'][1] == 'Maintainability' and table_rows['NFR-WEB01'][1] == 'Portability'
    assert all(table_rows[f'NFR-C{i}'][1] == 'Compliance' for i in range(16,20))
    assert '300 секунд' in table_rows['BR-02'][3]
    with zipfile.ZipFile(OUT/'requirements_specification.docx') as word:
        for number, name in enumerate(('02_search_process','02_review_process','03_use_cases'), 1):
            assert word.read(f'word/media/image{number}.png') == (OUT/'diagrams'/f'{name}.png').read_bytes()
    checks.append('Word: 16 template tables, exact FR/NFR row matches with sources, verification conditions and updated UML/BPMN images')
    with zipfile.ZipFile(OUT/'diagrams_sources.zip') as z:
        assert z.read('original/sec(2).drawio')==(ROOT/'sec(2).drawio').read_bytes()
        assert len([n for n in z.namelist() if n.endswith('.bpmn')])==2
        assert len(z.namelist())==9+len(DIAGRAMS)
        for path in z.namelist():
            if path.startswith('diagrams/'):
                assert z.read(path)==(OUT/path).read_bytes()
    checks.append('Archive: original user BPMN and all editable architecture sources match the files on disk')
    missing=[]
    for file in list(OUT.glob('*.md'))+list((OUT/'sources').glob('*.md'))+[ROOT/'README.md',ROOT/'stakeholders.md',ROOT/'requirements_plan.md']:
        for target in re.findall(r'!?\[[^\]]*\]\(([^)]+)\)',file.read_text(encoding='utf-8')):
            if not re.match(r'^https?://',target) and not (file.parent/target.split('#')[0]).exists():missing.append((file.name,target))
    assert not missing,missing
    checks.append('All local Markdown links and figure references resolve')
    pdf=pymupdf.open(OUT/'requirements_specification.pdf')
    alltext='\n'.join(p.get_text() for p in pdf)
    assert all(x in alltext for x in (requirements[-1][0],'NFR-DSK07','Деревянко','Евграфов','C3. Модули серверного API','Глоссарий','Заключение'))
    assert all(f'Название Use Case — {case}' in alltext for case in cases)
    assert 30<=len(pdf)<=40,('expected report length 30–40 pages',len(pdf))
    for i,page in enumerate(pdf):
        assert page.get_text().strip() or page.get_images(),('empty page',i+1)
        for b in page.get_text('blocks'):
            assert b[0]>=-1 and b[1]>=-1 and b[2]<=page.rect.width+1 and b[3]<=page.rect.height+1,('outside page',i+1,b[:4])
    pdf_toc = {' '.join(title.split()):page for level,title,page in pdf.get_toc() if level <= 2 and title != 'Содержание'}
    printed_toc = {line.rsplit('..',1)[0].rstrip('.'):int(line.rsplit('..',1)[1])
                   for line in pdf[1].get_text().splitlines() if re.search(r'\.\.\d+$',line)}
    assert printed_toc == pdf_toc and len(pdf_toc) >= 30, (printed_toc, pdf_toc)
    word_toc = {}
    for paragraph in doc.paragraphs:
        if paragraph._p.xpath('.//w:instrText[contains(text(), "PAGEREF CourseworkToc")]'):
            title,number = paragraph.text.split('\t')
            word_toc[title] = int(number)
    assert word_toc == pdf_toc
    assert len(pdf[1].get_links()) >= len(pdf_toc)
    checks.append('Word and PDF: section and subsection numbers agree with the PDF bookmarks; PDF table of contents links resolve')
    with zipfile.ZipFile(OUT/'defense_presentation.pptx') as deck, pymupdf.open(OUT/'defense_presentation.pdf') as preview:
        presentation_slides = len(preview)
        count = sum(bool(re.fullmatch(r'ppt/slides/slide\d+\.xml', name)) for name in deck.namelist())
        assert presentation_slides == count == 10
        notes = [deck.read(f'ppt/notesSlides/notesSlide{i}.xml').decode('utf-8') for i in range(1, count+1)]
        times = [re.search(r'\b(\d+:\d\d)–(\d+:\d\d) · ', note).groups() for note in notes]
        assert times[0][0] == '0:00' and times[-1][-1] == '6:55'
        assert all(end == next_start for (_,end),(next_start,_) in zip(times, times[1:]))
        slide_titles = {4:'Поиск и выбор заведения', 5:'Публикация отзыва с модерацией',
                        8:'Как проверим доступ и восстановление', 9:'Как измерим результат пилота'}
        for number, title in slide_titles.items():
            assert title in preview[number-1].get_text()
            assert title in deck.read(f'ppt/slides/slide{number}.xml').decode('utf-8')
        assert all(preview[number-1].get_images() for number in (4,5))
    checks.append('Defense presentation: ten slides in both formats, both BPMN processes and speaker notes totaling 6:55')
    submission = ('requirements_specification.pdf','requirements_specification.docx',
                  'defense_presentation.pptx','defense_presentation.pdf','diagrams_sources.zip')
    with zipfile.ZipFile(ROOT/'shawarma_coursework.zip') as archive:
        assert set(archive.namelist())==set(submission)
        assert all(archive.read(name)==(OUT/name).read_bytes() for name in submission)
    checks.append('Final ZIP includes the current Word/PDF report, PPTX/PDF presentation and editable diagrams archive')
    p=OUT/'validation.json'
    result = {'pdf_pages':len(pdf), 'requirements':len(expected), 'use_case_step_rows':case_rows, 'nonfunctional_requirements':len(found),
              'use_cases':sorted(cases), 'main_business_requirements':['BR-01','BR-02','BR-03'],
              'bpmn_models':model_checks, 'presentation_slides':presentation_slides, 'checks':checks}
    p.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':validate()
