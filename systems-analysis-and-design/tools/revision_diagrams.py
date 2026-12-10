"""Two business processes with one completion each; no technical error branches."""
from pathlib import Path
import xml.etree.ElementTree as E


def native(d,out):
    ns={'bpmn':'http://www.omg.org/spec/BPMN/20100524/MODEL','bpmndi':'http://www.omg.org/spec/BPMN/20100524/DI','dc':'http://www.omg.org/spec/DD/20100524/DC','di':'http://www.omg.org/spec/DD/20100524/DI','xsi':'http://www.w3.org/2001/XMLSchema-instance'}
    for k,v in ns.items():E.register_namespace(k,v)
    def tag(s):a,b=s.split(':');return '{'+ns[a]+'}'+b
    root=E.Element(tag('bpmn:definitions'),id='Definitions_'+d.name,targetNamespace='https://example.org/shawarma/requirements')
    coll=E.SubElement(root,tag('bpmn:collaboration'),id='Collaboration')
    lookup={n['id']:n for n in d.nodes}
    participants=[n for n in d.nodes if n['kind'] in ('pool','blackbox')]
    full=next(n for n in participants if n['kind']=='pool')
    for n in participants:
        attrs={'id':n['id'],'name':n['text']}
        if n['kind']=='pool':attrs['processRef']='Process'
        E.SubElement(coll,tag('bpmn:participant'),attrs)
    for ed in d.edges:
        if ed['kind']=='message':E.SubElement(coll,tag('bpmn:messageFlow'),id=ed['id'],name=ed['label'],sourceRef=ed['source'],targetRef=ed['target'])
    p=E.SubElement(root,tag('bpmn:process'),id='Process',isExecutable='false')
    lanes=[n for n in d.nodes if n['kind']=='lane']
    ls=E.SubElement(p,tag('bpmn:laneSet'),id='LaneSet')
    for lane in lanes:
        el=E.SubElement(ls,tag('bpmn:lane'),id=lane['id'],name=lane['text'])
        for n in d.nodes:
            if n['parent']==lane['id']:E.SubElement(el,tag('bpmn:flowNodeRef')).text=n['id']
    for n in d.nodes:
        if n['kind'] in ('pool','lane','blackbox'):continue
        kind=n['kind']
        typ={'start':'startEvent','end':'endEvent','intermediate':'intermediateThrowEvent','gateway':'exclusiveGateway'}.get(kind,kind)
        attrs={'id':n['id'],'name':n['text'].replace('\n',' ')}
        if kind=='gateway':
            inc=sum(ed['kind']=='sequence' and ed['target']==n['id'] for ed in d.edges)
            outc=sum(ed['kind']=='sequence' and ed['source']==n['id'] for ed in d.edges)
            attrs['gatewayDirection']='Converging' if inc>1 else 'Diverging'
            assert (inc==1 and outc==2) or (inc==2 and outc==1),(n['id'],inc,outc)
        el=E.SubElement(p,tag('bpmn:'+typ),attrs)
        for ed in d.edges:
            if ed['kind']!='sequence':continue
            if ed['target']==n['id']:E.SubElement(el,tag('bpmn:incoming')).text=ed['id']
            if ed['source']==n['id']:E.SubElement(el,tag('bpmn:outgoing')).text=ed['id']
    for ed in d.edges:
        if ed['kind']!='sequence':continue
        attrs={'id':ed['id'],'sourceRef':ed['source'],'targetRef':ed['target']}
        if ed['label']:attrs['name']=ed['label']
        el=E.SubElement(p,tag('bpmn:sequenceFlow'),attrs)
        if lookup[ed['source']]['kind']=='gateway' and sum(e['kind']=='sequence' and e['source']==ed['source'] for e in d.edges)>1:
            assert ed['label'],ed['id']
            E.SubElement(el,tag('bpmn:conditionExpression'),{tag('xsi:type'):'bpmn:tFormalExpression'}).text=ed['label']
    diagram=E.SubElement(root,tag('bpmndi:BPMNDiagram'),id='Diagram')
    plane=E.SubElement(diagram,tag('bpmndi:BPMNPlane'),id='Plane',bpmnElement='Collaboration')
    for n in d.nodes:
        attrs={'id':n['id']+'_di','bpmnElement':n['id']}
        if n['kind'] in ('pool','lane','blackbox'):attrs['isHorizontal']='true'
        shape=E.SubElement(plane,tag('bpmndi:BPMNShape'),attrs)
        E.SubElement(shape,tag('dc:Bounds'),x=str(n['x']),y=str(n['y']),width=str(n['w']),height=str(n['h']))
        if n['kind'] in ('start','end','intermediate','gateway') and n['text']:
            lab=E.SubElement(shape,tag('bpmndi:BPMNLabel'))
            x=n['x']+n['w']/2-70;y=n['y']+n['h']+7
            if n.get('label_pos')=='right':x=n['x']+n['w']+10;y=n['y']-5
            elif n['kind']=='gateway' and n.get('label_pos')!='below':y=n['y']-45
            E.SubElement(lab,tag('dc:Bounds'),x=str(x),y=str(y),width='140',height='45')
    for ed in d.edges:
        edge=E.SubElement(plane,tag('bpmndi:BPMNEdge'),id=ed['id']+'_di',bpmnElement=ed['id'])
        for x,y in ed['points']:E.SubElement(edge,tag('di:waypoint'),x=str(x),y=str(y))
        if ed['label']:
            lab=E.SubElement(edge,tag('bpmndi:BPMNLabel'));x,y=ed['label_at']
            E.SubElement(lab,tag('dc:Bounds'),x=str(x-45),y=str(y-20),width='90',height='35')
    E.indent(root);E.ElementTree(root).write(out/(d.name+'.bpmn'),encoding='utf-8',xml_declaration=True)


def search(Drawing,out):
    d=Drawing('02_search_process',2400,1040,'BPMN 2.0 · Поиск и выбор заведения · TO-BE')
    d.node('Pool','pool',50,120,2300,600,'Выбор заведения через агрегатор',color='#ffffff')
    d.node('VisitorLane','lane',92,120,2258,280,'Посетитель',parent='Pool',color='#f3f7fc')
    d.node('SystemLane','lane',92,400,2258,320,'Агрегатор',parent='Pool',color='#eff7f3')
    d.node('Maps','blackbox',50,820,2300,85,'Картографический сервис · закрытый пул',color='#fff6df')
    V='VisitorLane';S='SystemLane'
    for args in [
        ('Start','start',170,207,36,36,'Начало выбора'),
        ('Point','userTask',250,190,170,74,'Задать исходную\nточку поиска'),
        ('MergeSearch','gateway',480,200,50,50,''),
        ('Criteria','userTask',600,190,170,74,'Задать радиус\nи условие рейтинга'),
        ('Adjust','userTask',810,300,170,60,'Изменить условия\nпоиска'),
        ('Choose','userTask',1190,190,170,74,'Выбрать заведение\nиз списка'),
        ('RouteNeeded','gateway',1530,200,50,50,'Нужен\nмаршрут?'),
        ('ReadRoute','userTask',1920,190,170,74,'Получить маршрут\nк выбранной точке'),
        ('MergeEnd','gateway',2130,200,50,50,''),
        ('End','end',2250,207,36,36,'Заведение выбрано'),
    ]:d.node(*args,parent=V)
    for args in [
        ('Locate','serviceTask',250,460,170,74,'Определить координаты\nисходной точки'),
        ('Find','serviceTask',600,460,170,74,'Найти действующие\nточки по условиям'),
        ('Matches','gateway',810,472,50,50,'Есть подходящие\nточки?'),
        ('List','serviceTask',980,460,170,74,'Предоставить список\nс расстояниями\nи оценками'),
        ('Card','serviceTask',1190,460,170,74,'Предоставить карточку\nвыбранного заведения'),
        ('CardReady','intermediate',1420,479,36,36,'Карточка\nпредоставлена'),
        ('Route','serviceTask',1680,460,180,74,'Запросить маршрут\nот исходной точки\nк заведению'),
    ]:d.node(*args,parent=S)
    next(n for n in d.nodes if n['id']=='Matches')['label_pos']='below'
    next(n for n in d.nodes if n['id']=='RouteNeeded')['label_pos']='right'
    edges=[
        ('Start','Point',[(206,225),(250,225)],'',None),
        ('Point','Locate',[(335,264),(335,460)],'',None),
        ('Locate','MergeSearch',[(420,497),(450,497),(450,225),(480,225)],'',None),
        ('MergeSearch','Criteria',[(530,225),(600,225)],'',None),
        ('Criteria','Find',[(685,264),(685,460)],'',None),
        ('Find','Matches',[(770,497),(810,497)],'',None),
        ('Matches','List',[(860,497),(980,497)],'Да',(920,485)),
        ('Matches','Adjust',[(835,472),(835,420),(895,420),(895,360)],'Нет',(890,410)),
        ('Adjust','MergeSearch',[(810,330),(505,330),(505,250)],'',None),
        ('List','Choose',[(1065,460),(1065,225),(1190,225)],'',None),
        ('Choose','Card',[(1275,264),(1275,460)],'',None),
        ('Card','CardReady',[(1360,497),(1420,497)],'',None),
        ('CardReady','RouteNeeded',[(1456,497),(1490,497),(1490,225),(1530,225)],'',None),
        ('RouteNeeded','Route',[(1555,250),(1555,360),(1770,360),(1770,460)],'Да',(1650,350)),
        ('RouteNeeded','MergeEnd',[(1555,200),(1555,164),(2155,164),(2155,200)],'Нет',(1880,182)),
        ('Route','ReadRoute',[(1860,497),(1890,497),(1890,290),(2005,290),(2005,264)],'',None),
        ('ReadRoute','MergeEnd',[(2090,225),(2130,225)],'',None),
        ('MergeEnd','End',[(2180,225),(2250,225)],'',None),
    ]
    for i,(a,b,pts,label,loc) in enumerate(edges):d.edge(f'F{i+1}',a,b,pts,label=label,label_at=loc)
    for i,(a,b,pts,label,loc) in enumerate([
        ('Locate','Maps',[(300,534),(300,780),(320,780),(320,820)],'Адрес',(250,770)),
        ('Maps','Locate',[(400,820),(400,760),(390,760),(390,534)],'Координаты',(465,750)),
        ('Route','Maps',[(1720,534),(1720,780),(1720,820)],'Две точки',(1650,770)),
        ('Maps','Route',[(1830,820),(1830,760),(1820,760),(1820,534)],'Маршрут',(1900,750)),
    ]):d.edge(f'M{i+1}',a,b,pts,'message',label,loc)
    d.note(50,940,'Один экземпляр процесса — один выбор заведения. XOR-развилки имеют отдельные XOR-слияния. При пустом результате повторяется поиск.',17)
    d.export();native(d,out)
    return d


def review(Drawing,out):
    d=Drawing('02_review_process',2400,1020,'BPMN 2.0 · Публикация отзыва с модерацией · TO-BE')
    d.node('Pool','pool',50,120,2300,710,'Публикация и рассмотрение отзыва',color='#ffffff')
    d.node('AuthorLane','lane',92,120,2258,200,'Автор отзыва',parent='Pool',color='#f3f7fc')
    d.node('SystemLane','lane',92,320,2258,280,'Агрегатор',parent='Pool',color='#eff7f3')
    d.node('ModeratorLane','lane',92,600,2258,230,'Модератор',parent='Pool',color='#fff6df')
    A='AuthorLane';S='SystemLane';M='ModeratorLane'
    for args in [
        ('Start','start',170,207,36,36,'Нужно оценить\nзаведение'),
        ('Submit','userTask',250,190,170,74,'Передать оценку\nи текст отзыва'),
        ('Result','userTask',2000,190,170,74,'Получить результат\nрассмотрения'),
        ('End','end',2250,207,36,36,'Отзыв рассмотрен'),
    ]:d.node(*args,parent=A)
    for args in [
        ('Accept','serviceTask',470,365,170,74,'Принять отзыв\nна рассмотрение'),
        ('Waiting','intermediate',690,384,36,36,'Отзыв передан\nна модерацию'),
        ('Publish','serviceTask',1190,365,170,74,'Зафиксировать\nпубликацию отзыва'),
        ('Rating','serviceTask',1390,365,170,74,'Обновить собственный\nрейтинг заведения'),
        ('Reject','serviceTask',1390,505,170,74,'Сохранить статус\nи причину'),
        ('Merge','gateway',1640,377,50,50,''),
        ('Notify','serviceTask',1770,365,180,74,'Предоставить автору\nсостояние и причину\nпри отклонении'),
    ]:d.node(*args,parent=S)
    for args in [
        ('Moderate','userTask',810,640,170,74,'Проверить отзыв\nпо правилам публикации'),
        ('Decision','gateway',1070,652,50,50,'Отзыв соответствует\nправилам?'),
        ('Reason','userTask',1190,730,170,64,'Отклонить отзыв\nи указать причину'),
    ]:d.node(*args,parent=M)
    next(n for n in d.nodes if n['id']=='Decision')['label_pos']='below'
    edges=[
        ('Start','Submit',[(206,225),(250,225)],'',None),
        ('Submit','Accept',[(420,225),(555,225),(555,365)],'',None),
        ('Accept','Waiting',[(640,402),(690,402)],'',None),
        ('Waiting','Moderate',[(726,402),(760,402),(760,677),(810,677)],'',None),
        ('Moderate','Decision',[(980,677),(1070,677)],'',None),
        ('Decision','Publish',[(1095,652),(1095,402),(1190,402)],'Да',(1125,505)),
        ('Decision','Reason',[(1120,677),(1275,677),(1275,730)],'Нет',(1200,666)),
        ('Publish','Rating',[(1360,402),(1390,402)],'',None),
        ('Rating','Merge',[(1560,402),(1640,402)],'',None),
        ('Reason','Reject',[(1360,762),(1475,762),(1475,579)],'',None),
        ('Reject','Merge',[(1560,542),(1665,542),(1665,427)],'',None),
        ('Merge','Notify',[(1690,402),(1770,402)],'',None),
        ('Notify','Result',[(1950,402),(2085,402),(2085,264)],'',None),
        ('Result','End',[(2170,225),(2250,225)],'',None),
    ]
    for i,(a,b,pts,label,loc) in enumerate(edges):d.edge(f'F{i+1}',a,b,pts,label=label,label_at=loc)
    d.note(50,890,'Бизнес-развилка: допустимый отзыв публикуется и влияет на рейтинг; отклонённый сохраняется с причиной и не влияет на рейтинг.',17)
    d.note(50,925,'Взаимоисключающие ветви объединены перед предоставлением результата автору. На диаграмме одно начало и одно общее завершение.',17)
    d.export();native(d,out)
    return d


def authentication(Drawing,out):
    d=Drawing('03_authentication',1600,880,'UML · Вход и выход для пользовательских ролей')
    d.node('System','boundary',620,150,600,520,'Агрегатор оценок шавермы',color='#f7faff')
    d.node('UC15','uc',770,245,300,100,'UC-15\nВойти в систему',parent='System')
    d.node('UC16','uc',770,445,300,100,'UC-16\nВыйти из системы',parent='System')
    actors=[('Visitor',160,145,'Посетитель'),('Author',160,320,'Автор отзывов'),('Moderator',160,495,'Модератор'),('Editor',1370,205,'Редактор каталога'),('Admin',1370,455,'Администратор')]
    for id,x,y,label in actors:d.node(id,'actor',x,y,60,90,label)
    for i,(id,_,_,_) in enumerate(actors):
        n=next(n for n in d.nodes if n['id']==id)
        x=n['x'];y=n['y']+45
        for use_case, target_y in [('UC15',295),('UC16',495)]:
            pts=[(x+60,y),(770,target_y)] if x<620 else [(x,y),(1070,target_y)]
            d.edge(f'A{i}_{use_case}',id,use_case,pts,'association')
    d.note(50,735,'Вход открывает сеанс с назначенными полномочиями. Выход завершает текущий сеанс пользователя.',17)
    d.note(50,775,'Авторизация проверяется для защищённых операций. UC-15 и UC-16 доступны всем пяти пользовательским ролям.',17)
    d.export()
    p=['@startuml','left to right direction','skinparam defaultFontName Arial']
    for id,_,_,label in actors:p.append(f'actor "{label}" as {id}')
    p+=['rectangle "Агрегатор оценок шавермы" {','usecase "UC-15\\nВойти в систему" as UC15',
        'usecase "UC-16\\nВыйти из системы" as UC16','}']
    p += [f'{id} -- {uc}' for id,_,_,_ in actors for uc in ('UC15','UC16')]+['@enduml']
    (out/'03_authentication.puml').write_text('\n'.join(p)+'\n',encoding='utf-8')
    return d


def build(Drawing,out):
    return search(Drawing,out),review(Drawing,out),authentication(Drawing,out)
