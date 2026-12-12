import bpy, bmesh, math, json
from mathutils import Vector, Matrix
from pathlib import Path

ROOT=Path(r'D:\polyg')
WORK=ROOT/'_work'
OUT=ROOT/'Комнаты_артема_игровой_блокинг.blend'
PREVIEW=ROOT/'Превью_игрового_макета'
PREVIEW.mkdir(exist_ok=True)
FLOOR=-0.6492296457290649
XY=3.0                 # 2x metric normalization, followed by 1.5x wider plan.
Z=2.0
source=json.loads((WORK/'geometry.json').read_text(encoding='utf-8'))
bounds={r['name']:r['bounds'] for r in source}
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=1.0
scene.unit_settings.length_unit='METERS'
scene['plan_width_multiplier']=1.5
scene['source_metric_multiplier']=2.0
scene['player_height_m']=1.80
scene['player_diameter_m']=0.60
scene['source_file']='Комнаты_артема.blend'
scene['description']='Примитивный игровой блокинг. План ×1.5 относительно мебели. Геометрия без игровых скриптов.'

COLS={}
for title in ['01_Архитектура','02_Двери_и_окна','03_Мебель','04_Предметы','05_Свет','06_Камеры','07_Масштаб_игрока','08_Потолок']:
    col=bpy.data.collections.new(title);scene.collection.children.link(col);COLS[title[:2]]=col

def move(ob,key):
    for col in list(ob.users_collection):col.objects.unlink(ob)
    COLS[key].objects.link(ob)

def material(name,rgba,rough=.75,metal=0,emission=0):
    mat=bpy.data.materials.new(name);mat.diffuse_color=rgba;mat.use_nodes=True
    bs=mat.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=rgba;bs.inputs['Roughness'].default_value=rough
    bs.inputs['Metallic'].default_value=metal
    if emission:
        bs.inputs['Emission Color'].default_value=rgba;bs.inputs['Emission Strength'].default_value=emission
    return mat

M={
 'wall':material('Блокинг · стены',(.62,.65,.65,1)),
 'floor':material('Блокинг · пол',(.38,.40,.40,1)),
 'wood':material('Блокинг · мебель',(.46,.32,.21,1)),
 'lightwood':material('Блокинг · столешницы',(.64,.48,.32,1)),
 'metal':material('Блокинг · тёмные детали',(.075,.09,.105,1),.55,.3),
 'door':material('Блокинг · двери',(.45,.52,.54,1)),
 'sofa':material('Блокинг · диван',(.24,.33,.38,1)),
 'white':material('Блокинг · светлые детали',(.78,.79,.76,1)),
 'bed':material('Блокинг · кровать',(.36,.42,.46,1)),
 'screen':material('Блокинг · экран',(.045,.11,.16,1),.22,.15,.10),
 'glass':material('Блокинг · стекло',(.24,.42,.49,1),.26,.12),
 'key':material('Блокинг · ключ',(.78,.54,.14,1),.4,.65),
 'plant':material('Блокинг · растение',(.22,.33,.22,1)),
 'lamp':material('Блокинг · лампа',(.92,.70,.34,1),.45,0,1.5),
}

def assign(ob,mat):
    ob.data.materials.clear();ob.data.materials.append(M[mat]);ob.color=M[mat].diffuse_color

def box(name,location,size,mat='wood',collection='03',bevel=0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=location)
    ob=bpy.context.object;ob.name=name;ob.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    assign(ob,mat);move(ob,collection)
    if bevel:
        mod=ob.modifiers.new('Небольшая фаска','BEVEL');mod.width=bevel;mod.segments=1
    return ob

def cylinder(name,location,radius,depth,mat='metal',collection='04',vertices=12):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices,radius=radius,depth=depth,location=location)
    ob=bpy.context.object;ob.name=name;assign(ob,mat);move(ob,collection)
    return ob

def parent_keep(ob,parent):
    world=ob.matrix_world.copy();ob.parent=parent;ob.matrix_world=world

def origin_at(ob,pivot):
    offset=Vector(pivot)-ob.location
    ob.data.transform(Matrix.Translation(-offset));ob.location=pivot

def center_old(name):
    b=bounds[name]
    return Vector(((b[0][0]+b[0][1])*.5*XY,(b[1][0]+b[1][1])*.5*XY,((b[2][0]+b[2][1])*.5-FLOOR)*Z))

def resize_original(ob):
    center=center_old(ob.name);oldbounds=bounds[ob.name]
    oldcenter=Vector(tuple(sum(b)/2 for b in oldbounds))
    verts=[ob.matrix_world@v.co for v in ob.data.vertices]
    for v,p in zip(ob.data.vertices,verts):v.co=(p-oldcenter)*Z
    ob.matrix_world=Matrix.Translation(center)
    ob.data.update()
    bpy.context.view_layer.update()
    return ob

# Preserve the source wall topology and its existing openings, widening the entire plan.
architecture=bpy.data.objects['Cube']
for v in architecture.data.vertices:
    p=architecture.matrix_world@v.co;v.co=(p.x*XY,p.y*XY,(p.z-FLOOR)*Z)
architecture.matrix_world=Matrix.Identity(4)
architecture.name='Стены_и_пол_проходы_х1_5'
move(architecture,'01')
architecture.data.materials.clear()
architecture.data.materials.append(M['wall']);architecture.data.materials.append(M['floor'])
bm=bmesh.new();bm.from_mesh(architecture.data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(architecture.data);bm.free()
for p in architecture.data.polygons:
    p.material_index=1 if p.normal.z>.8 and p.center.z<.1 else 0
architecture['collision']='static_mesh'
architecture['horizontal_passages_multiplier']=1.5

# Remove oversized door placeholders, default camera/light, and the two TV blocks.
remove=['Куб','Куб.001','Куб.002','Куб.003','Куб.004','Camera','Light','Пустышка']
for name in remove:
    ob=bpy.data.objects.get(name)
    if ob:bpy.data.objects.remove(ob,do_unlink=True)

# Keep and organize the other original primitive furniture.
old_names={'Куб.005':('Кухня_нижние_тумбы','wood'),'Куб.006':('Кровать_блок','bed'),
 'Куб.007':('Кухня_навесные_шкафы','wood'),'Куб.008':('Холодильник_блок','white'),
 'Куб.009':('Санузел_тумба','white'),'Куб.010':('Санузел_зеркало','glass'),
 'Куб.011':('Комната_низкая_тумба','wood'),'Куб.012':('Душевая_блок','white')}
for old,(new,mat) in old_names.items():
    ob=resize_original(bpy.data.objects[old]);ob.name=new;assign(ob,mat);move(ob,'03')
    ob['collision']='box'

# Snap wall furniture back to the wall after spacing out its centers.
RIGHT=2.2937231063842773*XY
for name in ['Кухня_нижние_тумбы','Кухня_навесные_шкафы','Санузел_тумба']:
    ob=bpy.data.objects[name];ob.location.x=RIGHT-ob.dimensions.x/2-.035
for name in ['Кухня_нижние_тумбы','Кухня_навесные_шкафы']:
    bpy.data.objects[name].location.y=2.93
bpy.data.objects['Санузел_зеркало'].location.x=RIGHT-.04
bed=bpy.data.objects['Кровать_блок']
bed.location.y=-1.9894486665725708*XY+bed.dimensions.y/2+.15

base=bpy.data.objects['Кухня_нижние_тумбы']
b=base.location;w=base.dimensions
counter_z=b.z+w.z/2+.045
box('Кухня_столешница',(b.x,b.y,counter_z),(w.x+.08,w.y+.04,.09),'lightwood')
for i in range(5):
    y=b.y-w.y/2+(i+.5)*w.y/5
    box(f'Кухня_фасад_{i+1}',(b.x-w.x/2-.018,y,.45),(.035,w.y/5-.025,.76),'wood')
    box(f'Кухня_ручка_{i+1}',(b.x-w.x/2-.05,y,.76),(.045,.17,.035),'metal')
box('Кухня_мойка_блок',(b.x,b.y+.9,counter_z+.055),(.52,.65,.025),'metal')
for dy in [-.16,.16]:
    for dx in [-.16,.16]:
        cylinder('Кухня_конфорка',(b.x+dx,b.y-.85+dy,counter_z+.055),.115,.02,'metal','03')
fridge=bpy.data.objects['Холодильник_блок']
box('Холодильник_ручка',(fridge.location.x-fridge.dimensions.x/2-.045,fridge.location.y+.2,1.25),(.04,.04,.55),'metal')
for dx in [-.45,.45]:
    box('Кровать_подушка',(bed.location.x+dx,bed.location.y-bed.dimensions.y/2+.43,.68),(.72,.45,.14),'white',bevel=.025)

# Door clear widths are 1.5 times their source widths after metric normalization.
passages=[]
def doorway(name,axis,plane,lo,hi,height,angle=None,mat='door'):
    width=hi-lo;z0=.0067
    jamb=.075;wall_depth=.26 if axis=='Y' else .32
    for side,pos in [('левый',lo-jamb/2),('правый',hi+jamb/2)]:
        loc=(pos,plane,height/2) if axis=='Y' else (plane,pos,height/2)
        dims=(jamb,wall_depth,height) if axis=='Y' else (wall_depth,jamb,height)
        box(name+'_косяк_'+side,loc,dims,'metal','02')
    loc=((lo+hi)/2,plane,height+.04) if axis=='Y' else (plane,(lo+hi)/2,height+.04)
    dims=(width+.15,wall_depth,.08) if axis=='Y' else (wall_depth,width+.15,.08)
    box(name+'_перемычка',loc,dims,'metal','02')
    if angle is not None:
        leaf_width=width-.055
        hinge=Vector((lo+.025,plane,z0)) if axis=='Y' else Vector((plane,lo+.025,z0))
        loc=hinge+Vector((leaf_width/2,0,(height-.025)/2)) if axis=='Y' else hinge+Vector((0,leaf_width/2,(height-.025)/2))
        dims=(leaf_width,.065,height-.025) if axis=='Y' else (.065,leaf_width,height-.025)
        leaf=box(name+'_полотно',loc,dims,mat,'02')
        origin_at(leaf,hinge)
        handle_loc=hinge+Vector((leaf_width-.15,-.067,1.02)) if axis=='Y' else hinge+Vector((-.067,leaf_width-.15,1.02))
        handle=box(name+'_ручка',handle_loc,(.15,.09,.04) if axis=='Y' else (.09,.15,.04),'metal','02')
        parent_keep(handle,leaf)
        leaf.rotation_euler.z=math.radians(angle)
        leaf['interactive_role']='exit_door' if 'Выход' in name else 'door'
        leaf['closed_angle_deg']=0;leaf['open_angle_deg']=angle
        leaf['clear_opening_width_m']=round(width,3);leaf['collision']='moving_box'
    entry={'name':name,'axis':axis,'plane':plane,'lo':lo,'hi':hi,'height':height,
           'source_width_m':width/1.5,'new_width_m':width,'multiplier':1.5}
    passages.append(entry)
    return entry

parts=source[1]['parts']
for i,part in enumerate(parts[:5]):
    b=part['bounds'];height=(b[2][1]-FLOOR)*Z
    if i==0:
        doorway('Балконный_проём','X',(-1.5244125-1.391183)*1.5,b[1][0]*XY,b[1][1]*XY,height)
    elif i==1:
        doorway('Выходная_дверь','Y',(2.002273+2.107473)*1.5,b[0][0]*XY,b[0][1]*XY,height,-90)
    elif i==2:
        doorway('Дверь_душевой','Y',(-1.038365-1.107789)*1.5,b[0][0]*XY,b[0][1]*XY,height,-90)
    elif i==3:
        doorway('Дверь_гостиной','Y',.101523*1.5,b[0][0]*XY,b[0][1]*XY,height,90)
    elif i==4:
        doorway('Дверь_санузла','X',(1.332321+1.404938)*1.5,b[1][0]*XY,b[1][1]*XY,height,90)

# Two primitive windows, each with separate frame, mullions and glazing.
def window(name,x,y,width,bottom,top):
    h=top-bottom
    for yy in [y-width/2,y+width/2]:box(name+'_рама',(x,yy,(top+bottom)/2),(.16,.075,h+.12),'metal','02')
    for zz in [bottom,top]:box(name+'_рама',(x,y,zz),(.16,width+.1,.075),'metal','02')
    for i in [1,2,3]:box(name+'_переплёт',(x,y-width/2+width*i/4,(top+bottom)/2),(.13,.045,h),'metal','02')
    box(name+'_горизонталь',(x,y,(top+bottom)/2),(.13,width,.045),'metal','02')
    glass=box(name+'_стекло',(x+.015,y,(top+bottom)/2),(.025,width-.05,h-.05),'glass','02')
    glass['collision']='box'
    box(name+'_подоконник',(x+.12,y,bottom-.07),(.43,width+.20,.10),'white','02')

wb=parts[5]['bounds']
window('Окно_спальни',(-2.107473-1.96346)*1.5,(wb[1][0]+wb[1][1])*1.5,(wb[1][1]-wb[1][0])*XY,(wb[2][0]-FLOOR)*Z,(wb[2][1]-FLOOR)*Z)
window('Окно_балкона',(-2.360318-2.107473)*1.5,(.23802+1.87952)*1.5,(1.87952-.23802)*XY,1.05,3.10)
box('Балкон_нижнее_ограждение',(-2.360318-2.107473)*1.5*Vector((1,0,0))+Vector((0,(.23802+1.87952)*1.5,.52)),(.25,(1.87952-.23802)*XY,1.04),'wall','01')

# Primitive sofa: a seat, back, arms and cushions facing the existing TV wall.
sx,sy=-.7815487*XY,.3970948*XY
box('Диван_основание',(sx,sy,.28),(1.70,1.04,.34),'sofa',bevel=.025)
box('Диван_спинка',(sx,sy-.43,.72),(1.70,.18,.70),'sofa',bevel=.025)
for dx in [-.78,.78]:box('Диван_подлокотник',(sx+dx,sy,.59),(.15,1.04,.52),'sofa',bevel=.015)
for dx in [-.48,0,.48]:box('Диван_подушка',(sx+dx,sy+.04,.49),(.46,.78,.16),'sofa',bevel=.02)
for dx in [-.65,.65]:
    for dy in [-.36,.36]:box('Диван_ножка',(sx+dx,sy+dy,.09),(.08,.08,.18),'metal')

# Coffee table leaves a clear route through the center of the living room.
tx,ty=sx,3.40
box('Журнальный_стол_столешница',(tx,ty,.49),(1.20,.65,.08),'lightwood',bevel=.01)
for dx in [-.52,.52]:
    for dy in [-.25,.25]:box('Журнальный_стол_ножка',(tx+dx,ty+dy,.23),(.045,.045,.46),'metal')

# TV: separate case, front bezel, screen, lower chin and wall mount.
tvx=-.5842533*XY;tvy=5.86;tvz=1.95
body=box('Телевизор_корпус',(tvx,tvy,tvz),(2.32,.13,1.31),'metal',bevel=.012)
body['interactive_role']='screen'
screen=box('Телевизор_экран',(tvx,tvy-.072,tvz+.015),(2.20,.018,1.20),'screen')
parent_keep(screen,body)
chin=box('Телевизор_нижняя_рамка',(tvx,tvy-.085,tvz-.622),(2.24,.028,.045),'metal');parent_keep(chin,body)
led=box('Телевизор_индикатор',(tvx+.94,tvy-.104,tvz-.62),(.018,.008,.008),'lamp');parent_keep(led,body)
mount=box('Телевизор_настенное_крепление',(tvx,5.98,tvz),(.56,.12,.42),'metal');parent_keep(mount,body)

# Commode under the TV: left open compartment, two front doors, handles and feet.
cx,cy=tvx,5.58;cw,cd=2.80,.67
box('Комод_дно',(cx,cy,.16),(cw,cd,.08),'wood')
box('Комод_столешница',(cx,cy,.83),(cw+.04,cd+.04,.08),'lightwood')
box('Комод_задняя_стенка',(cx,cy+cd/2-.025,.50),(cw,.05,.62),'wood')
for xx in [cx-cw/2+.035,cx-.47,cx+cw/2-.035]:box('Комод_стойка',(xx,cy,.50),(.07,cd,.62),'wood')
for i,xx in enumerate([cx+.015,cx+.94]):
    box('Комод_дверца_'+str(i+1),(xx,cy-cd/2-.015,.50),(.89,.055,.60),'wood')
    box('Комод_ручка_'+str(i+1),(xx,cy-cd/2-.06,.68),(.23,.055,.035),'metal')
for dx in [-1.16,1.16]:
    for dy in [-.23,.23]:box('Комод_ножка',(cx+dx,cy+dy,.07),(.09,.09,.14),'metal')

# Small readable safe block and a separate key, both separate from the furniture.
safe_x=cx-.94;safe_y=cy-.015
safe=bpy.data.objects.new('Сейф_корпус',None);COLS['04'].objects.link(safe)
safe.location=(safe_x,safe_y,.47)
for dx in [-.325,.325]:
    side=box('Сейф_боковая_стенка',(safe_x+dx,safe_y,.47),(.05,.50,.51),'metal','04');parent_keep(side,safe)
for zz in [.235,.705]:
    side=box('Сейф_верх_низ',(safe_x,safe_y,zz),(.70,.50,.04),'metal','04');parent_keep(side,safe)
side=box('Сейф_задняя_стенка',(safe_x,safe_y+.23,.47),(.70,.04,.51),'metal','04');parent_keep(side,safe)
safe['interactive_role']='safe';safe['collision']='box'
door=box('Сейф_дверца',(safe_x,safe_y-.27,.47),(.63,.045,.44),'door','04')
origin_at(door,(safe_x-.315,safe_y-.27,.25))
for row in range(4):
    for col in range(3):
        key=box('Сейф_кнопка',(safe_x+.11+col*.04,safe_y-.301,.55-row*.042),(.027,.02,.027),'metal','04');parent_keep(key,door)
handle=box('Сейф_ручка',(safe_x-.12,safe_y-.32,.47),(.045,.055,.17),'metal','04');parent_keep(handle,door)
door['interactive_role']='safe_door';door['closed_angle_deg']=0
door.rotation_euler.z=math.radians(-30)
key=cylinder('Ключ_головка',(safe_x-.05,safe_y,.27),.055,.012,'key','04',12)
stem=box('Ключ_стержень',(safe_x+.055,safe_y,.27),(.16,.025,.012),'key','04')
tooth=box('Ключ_зубец',(safe_x+.11,safe_y-.022,.27),(.028,.035,.012),'key','04')
bpy.ops.object.select_all(action='DESELECT')
for ob in [key,stem,tooth]:ob.select_set(True)
bpy.context.view_layer.objects.active=key;bpy.ops.object.join();key.name='Ключ_от_выходной_двери';key['interactive_role']='door_key'

# Minimal clock and plant; no detailed decorative modeling.
clock=cylinder('Часы_циферблат',(tvx-2.12,5.945,2.26),.25,.055,'white')
clock.rotation_euler.x=math.pi/2
box('Часы_стрелка_длинная',(tvx-2.12,5.91,2.34),(.022,.018,.17),'metal','04')
hand=box('Часы_стрелка_короткая',(tvx-2.07,5.91,2.26),(.12,.018,.024),'metal','04')
pot=cylinder('Растение_кашпо',(-3.64,4.93,.24),.22,.48,'white')
for i in range(7):
    angle=i*2.4
    leaf=box('Растение_лист',(-3.64+.09*math.cos(angle),4.93+.09*math.sin(angle),.71+.035*(i%3)),(.055,.025,.62),'plant','04')
    leaf.rotation_euler=(.10*math.cos(angle),.15*math.sin(angle),angle)

# Two visible lamp primitives with real light objects for material/render views.
def light(name,loc,energy,size=1,kind='AREA',color=(1,.81,.61)):
    data=bpy.data.lights.new(name,kind);data.energy=energy;data.color=color
    if kind=='AREA':data.shape='DISK';data.size=size
    ob=bpy.data.objects.new(name,data);COLS['05'].objects.link(ob);ob.location=loc;return ob

pendant=(5.40,2.93,2.70)
cylinder('Подвес_плафон',pendant,.27,.22,'metal','05',12)
cylinder('Подвес_лампа',(pendant[0],pendant[1],2.58),.20,.035,'lamp','05',12)
cylinder('Подвес_провод',(pendant[0],pendant[1],3.01),.012,.42,'metal','05',8)
light('Свет_потолочный',(pendant[0],pendant[1],2.55),180,1)
lampx,lampy=-3.78,2.05
cylinder('Торшер_основание',(lampx,lampy,.045),.24,.09,'metal','05',12)
cylinder('Торшер_стойка',(lampx,lampy,.83),.025,1.58,'metal','05',8)
cylinder('Торшер_плафон',(lampx,lampy,1.61),.23,.24,'metal','05',12)
cylinder('Торшер_лампа',(lampx,lampy,1.48),.18,.025,'lamp','05',12)
light('Свет_торшер',(lampx,lampy,1.46),90,.65)
fill=light('Дневной_свет',(-4,1,7),1200,9,color=(.78,.88,1))

# Optional ceiling and a 1.8 m player reference are separate, disabled collections.
ceiling=box('Потолок_включить_для_игры',(.021,0,3.39),(14.205,12.65,.16),'wall','08')
COLS['08'].hide_render=True;COLS['08'].hide_viewport=True
player=cylinder('Игрок_габарит_1_8м',(-.15,-2.10,.90),.30,1.80,'white','07',12)
player.display_type='WIRE';player.hide_render=True;player['height_m']=1.8;player['radius_m']=.30
COLS['07'].hide_render=True;COLS['07'].hide_viewport=True

def camera(name,position,target,ortho=None,lens=24):
    data=bpy.data.cameras.new(name);ob=bpy.data.objects.new(name,data);COLS['06'].objects.link(ob)
    ob.location=position;ob.rotation_euler=(Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler()
    if ortho:data.type='ORTHO';data.ortho_scale=ortho
    else:data.lens=lens;data.clip_start=.05
    data.clip_end=200
    return ob

overview=camera('Камера_общий_вид',(17,-24,27),(0,.1,0.9),24)
top=camera('Камера_план',(0,.10,30),(0,.10,0),16)
firstperson=camera('Камера_игрок_1_7м',(-.12,-2.10,1.70),(-.12,2.20,1.70),lens=20)
living=camera('Камера_телевизор',(-.10,1.45,1.80),(-1.80,5.58,1.40),lens=23)
scene.camera=overview
scene.world.color=(.20,.20,.20)
scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.12,.15,.18,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.5
scene.render.engine='BLENDER_EEVEE'
scene.render.resolution_x=1600;scene.render.resolution_y=1200;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.view_settings.view_transform='AgX'

# The resulting file opens in a clean overview with materials and useful names.
for col in list(bpy.data.collections):
    if col not in COLS.values() and not col.objects and not col.children:bpy.data.collections.remove(col)
bpy.ops.object.select_all(action='DESELECT')
for screen_data in bpy.data.screens:
    for area in screen_data.areas:
        if area.type=='VIEW_3D':
            sp=area.spaces.active;sp.shading.type='SOLID';sp.shading.color_type='MATERIAL'
            sp.shading.light='STUDIO';sp.shading.show_cavity=True
            sp.clip_start=.03;sp.clip_end=200
            sp.overlay.show_floor=False;sp.overlay.show_axis_x=False;sp.overlay.show_axis_y=False
            rv=sp.region_3d;rv.view_distance=21;rv.view_location=(0,0,1)
            rv.view_rotation=overview.rotation_euler.to_quaternion();rv.view_perspective='ORTHO'

scene['doorway_measurements']=json.dumps(passages,ensure_ascii=False)
(WORK/'game_passages.json').write_text(json.dumps(passages,ensure_ascii=False,indent=2),encoding='utf-8')
scene.render.filepath=str(PREVIEW/'Общий_вид.png')
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(OUT))
print('SAVED_GAME_BLOCKOUT',str(OUT),flush=True)

# Fast neutral previews use the same geometry as the saved file.
scene.render.engine='BLENDER_WORKBENCH'
scene.display.shading.light='STUDIO';scene.display.shading.color_type='MATERIAL'
scene.display.shading.show_shadows=True;scene.display.shading.show_cavity=True
scene.display.shading.cavity_type='BOTH'
scene.display.shading.show_object_outline=True
scene.display.shading.background_type='WORLD';scene.world.color=(.20,.20,.20)
for cam,name in [(overview,'Общий_вид'),(top,'План_сверху'),(living,'Телевизор_и_комод'),(firstperson,'Вид_игрока')]:
    scene.camera=cam
    scene.render.resolution_x=1600;scene.render.resolution_y=1200
    if cam==top:scene.render.resolution_x=1400;scene.render.resolution_y=1400
    scene.render.filepath=str(PREVIEW/(name+'.png'))
    bpy.ops.render.render(write_still=True)
print('PREVIEWS_READY',flush=True)
