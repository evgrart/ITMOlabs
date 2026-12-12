import bpy, bmesh, math, json, hashlib, struct
from pathlib import Path
from mathutils import Vector

ROOT=Path(r'D:\polyg')
WORK=ROOT/'_work'
PATH=ROOT/'Комнаты_артема_игровой_блокинг.blend'
PREVIEW=ROOT/'Превью_игрового_макета'
scene=bpy.context.scene
assert bpy.data.filepath==str(PATH)
old_blanket=bpy.data.objects.get('Плед')
if old_blanket:
    assert old_blanket.get('criterion')=='Вторая модель с использованием физики ткани'
    old_mesh=old_blanket.data
    bpy.data.objects.remove(old_blanket,do_unlink=True)
    if old_mesh.users==0:bpy.data.meshes.remove(old_mesh)
tablecloth=bpy.data.objects['Скатерть']
table_modifier=next(m for m in tablecloth.modifiers if m.type=='CLOTH')
assert table_modifier.point_cache.is_baked

def shape_digest(ob):
    mesh=ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    data=b''.join(struct.pack('<fff',v.co.x,v.co.y,v.co.z) for v in mesh.vertices)
    ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh_clear()
    return hashlib.sha256(data).hexdigest()

scene.frame_set(80)
table_shape=shape_digest(tablecloth)
original_ids=set(ob.name for ob in scene.objects)

# Collision belongs to the bed, not to the fabric. Retain all existing furniture geometry.
bed=bpy.data.objects['Кровать_блок']
bm=bmesh.new();bm.from_mesh(bed.data)
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
if bm.calc_volume(signed=True)<0:bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
assert bm.calc_volume(signed=True)>0
bm.to_mesh(bed.data);bm.free();bed.data.update()
bed['surface_orientation']='outward; corrected for cloth collision'
for ob in [bed]+[ob for ob in scene.objects if ob.name.startswith('Кровать_подушка')]:
    if not any(m.type=='COLLISION' for m in ob.modifiers):
        ob.modifiers.new('Столкновение_для_пледа','COLLISION')
    ob.collision.thickness_outer=.012
    ob.collision.thickness_inner=.008
    ob.collision.cloth_friction=8

scene.frame_set(1)
width=2.70;depth=2.05;nx=55;ny=43
cx=bed.location.x;cy=-3.98;start_z=1.10
verts=[];faces=[]
for j in range(ny+1):
    v=j/ny
    for i in range(nx+1):
        u=i/nx
        # A shallow ripple prevents perfectly symmetrical settling.
        z=.009*math.sin(u*5*math.pi)*math.sin(v*4*math.pi)
        verts.append(((u-.5)*width,(v-.5)*depth,z))
for j in range(ny):
    for i in range(nx):
        k=j*(nx+1)+i
        faces.append((k,k+1,k+nx+2,k+nx+1))
mesh=bpy.data.meshes.new('Плед_сетка_для_физики')
mesh.from_pydata(verts,[],faces);mesh.update()
cloth=bpy.data.objects.new('Плед',mesh)
collection=bpy.data.collections.get('04_Предметы') or scene.collection
collection.objects.link(cloth)
cloth.location=(cx,cy,start_z)
cloth.rotation_euler.z=math.radians(3)
cloth['description']='Плед на кровати. Отдельная сетка, физика Cloth, кэш 1–100.'
cloth['criterion']='Вторая модель с использованием физики ткани'
cloth['initial_dimensions_m']=[width,depth]
uv=mesh.uv_layers.new(name='UVMap')
for poly in mesh.polygons:
    poly.use_smooth=True
    for loop_index in poly.loop_indices:
        idx=mesh.loops[loop_index].vertex_index
        uv.data[loop_index].uv=(idx%(nx+1)/nx,idx//(nx+1)/ny)

material=bpy.data.materials.get('Плед · тёплая ткань') or bpy.data.materials.new('Плед · тёплая ткань')
material.diffuse_color=(.56,.29,.12,1)
material.use_nodes=True
bs=material.node_tree.nodes.get('Principled BSDF')
bs.inputs['Base Color'].default_value=(.56,.29,.12,1)
bs.inputs['Roughness'].default_value=.94
bs.inputs['Sheen Weight'].default_value=.23
border=bpy.data.materials.get('Плед · светлая кайма') or bpy.data.materials.new('Плед · светлая кайма')
border.diffuse_color=(.77,.59,.37,1)
border.use_nodes=True
bs=border.node_tree.nodes.get('Principled BSDF')
bs.inputs['Base Color'].default_value=(.77,.59,.37,1)
bs.inputs['Roughness'].default_value=.94
bs.inputs['Sheen Weight'].default_value=.23
mesh.materials.append(material);mesh.materials.append(border)
for p in mesh.polygons:
    i=p.index%nx;j=p.index//nx
    p.material_index=1 if i<2 or i>=nx-2 or j<2 or j>=ny-2 else 0

mod=cloth.modifiers.new('Ткань_плед_запечено_1_100','CLOTH')
settings=mod.settings
settings.quality=8
settings.mass=.20
settings.tension_stiffness=18
settings.compression_stiffness=18
settings.shear_stiffness=8
settings.bending_stiffness=.35
settings.air_damping=3
settings.bending_damping=.5
mod.collision_settings.use_collision=True
mod.collision_settings.distance_min=.010
mod.collision_settings.collision_quality=4
mod.collision_settings.use_self_collision=True
mod.collision_settings.self_distance_min=.008
cache=mod.point_cache
cache.name='Pled'
cache.frame_start=1;cache.frame_end=100
cache.use_disk_cache=True
smooth=cloth.modifiers.new('Сглаживание_после_физики','SUBSURF')
smooth.subdivision_type='CATMULL_CLARK';smooth.levels=1;smooth.render_levels=1
solid=cloth.modifiers.new('Толщина_ткани_3мм','SOLIDIFY')
solid.thickness=.003;solid.offset=0

bpy.ops.object.select_all(action='DESELECT')
cloth.select_set(True);bpy.context.view_layer.objects.active=cloth
bpy.context.view_layer.update()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(PATH))
print('BLANKET_SETUP_SAVED',flush=True)
with bpy.context.temp_override(scene=scene,object=cloth,active_object=cloth,point_cache=cache):
    result=bpy.ops.ptcache.bake(bake=True)
print('BLANKET_BAKE',result,'BAKED',cache.is_baked,flush=True)
assert cache.is_baked
scene.frame_set(80)
bpy.context.view_layer.update()
assert table_modifier.point_cache.is_baked
assert shape_digest(tablecloth)==table_shape,'Existing tablecloth changed.'
assert original_ids.issubset({ob.name for ob in scene.objects})

ev=cloth.evaluated_get(bpy.context.evaluated_depsgraph_get())
points=[ev.matrix_world@v.co for v in ev.data.vertices]
lo=Vector(tuple(min(v[i] for v in points) for i in range(3)))
hi=Vector(tuple(max(v[i] for v in points) for i in range(3)))
assert lo.z>.08 and hi.z<1.5,(list(lo),list(hi))
assert hi.x-lo.x>1.8 and hi.y-lo.y>1.4
print('BLANKET_BOUNDS',list(lo),list(hi),flush=True)

# A dedicated saved camera makes the second cloth model easy to inspect.
camdata=bpy.data.cameras.new('Камера_плед')
cam=bpy.data.objects.new('Камера_плед',camdata)
cams=bpy.data.collections.get('06_Камеры') or scene.collection
cams.objects.link(cam)
cam.location=(cx+3.6,cy+4.0,3.7)
target=Vector((cx,-4.40,.43))
cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
camdata.type='ORTHO';camdata.ortho_scale=4.8
scene.camera=cam
scene['cloth_models_completed']=2
scene['cloth_final_frame']=80
scene['cloth_model_names']='Скатерть; Плед'
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.region_3d.view_location=(cx,-4.40,.50)
            space.region_3d.view_distance=5.8
            space.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
            space.region_3d.view_perspective='ORTHO'
for attr in ['name_filter','filter_text']:
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='OUTLINER' and hasattr(area.spaces.active,attr):setattr(area.spaces.active,attr,'')
scene.render.filepath=str(PREVIEW/'Плед_на_кровати.png')
bpy.ops.wm.save_as_mainfile(filepath=str(PATH))
report={'frame':80,'blanket_baked':cache.is_baked,'blanket_cache_name':cache.name,'blanket_vertices':len(mesh.vertices),'bounds':[list(lo),list(hi)],'existing_tablecloth_unchanged':True,'tablecloth_shape_digest':table_shape}
(WORK/'blanket_result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')

# Neutral previews are for reviewing the cloth shape; the saved file retains its scene lights.
scene.render.engine='BLENDER_WORKBENCH'
scene.display.shading.light='STUDIO';scene.display.shading.color_type='MATERIAL'
scene.display.shading.show_shadows=True;scene.display.shading.show_cavity=True
scene.display.shading.cavity_type='BOTH';scene.display.shading.background_type='WORLD'
scene.world.color=(.20,.20,.20)
scene.render.resolution_x=1500;scene.render.resolution_y=1200;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
bpy.ops.render.render(write_still=True)
scene.camera=bpy.data.objects['Камера_общий_вид']
scene.render.filepath=str(PREVIEW/'Общий_вид_с_пледом.png')
bpy.ops.render.render(write_still=True)
print('BLANKET_AND_PREVIEWS_READY',flush=True)
