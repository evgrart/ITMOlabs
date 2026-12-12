import bpy,math,json,hashlib,struct
from pathlib import Path
from mathutils import Vector
ROOT=Path(r'D:\polyg');PREVIEW=ROOT/'Превью_игрового_макета'
scene=bpy.context.scene
cloth=bpy.data.objects['Скатерть'];blanket=bpy.data.objects['Плед']
mod=next(m for m in cloth.modifiers if m.type=='CLOTH')
blanket_mod=next(m for m in blanket.modifiers if m.type=='CLOTH')
assert mod.point_cache.is_baked and blanket_mod.point_cache.is_baked
scene.frame_set(80)
def digest(ob):
    ev=ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=ev.to_mesh()
    data=b''.join(struct.pack('<fff',*v.co) for v in mesh.vertices)
    ev.to_mesh_clear()
    return hashlib.sha256(data).hexdigest()
old_blanket=digest(blanket)
cache=mod.point_cache
bpy.ops.object.select_all(action='DESELECT');cloth.select_set(True);bpy.context.view_layer.objects.active=cloth
with bpy.context.temp_override(scene=scene,object=cloth,active_object=cloth,point_cache=cache):
    bpy.ops.ptcache.free_bake()
scene.frame_set(1)
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
cloth.rotation_euler.z=math.radians(22)
cloth.location.z=1.05
cloth['angle_to_table_degrees']=22
cloth['description']='Скатерть по диагонали относительно стола; физика ткани, кэш 1–100.'
mod.settings.quality=8
mod.collision_settings.collision_quality=4
mod.collision_settings.use_self_collision=True
mod.collision_settings.self_distance_min=.008
cache.frame_start=1;cache.frame_end=100;cache.use_disk_cache=True

mat=bpy.data.materials.get('Скатерть · ткань') or bpy.data.materials.new('Скатерть · ткань')
mat.diffuse_color=(.73,.72,.67,1)
mat.use_nodes=True
bs=mat.node_tree.nodes.get('Principled BSDF')
bs.inputs['Base Color'].default_value=(.73,.72,.67,1)
bs.inputs['Roughness'].default_value=.94
bs.inputs['Sheen Weight'].default_value=.18
cloth.data.materials.clear();cloth.data.materials.append(mat)
for p in cloth.data.polygons:p.use_smooth=True
smooth=cloth.modifiers.new('Сглаживание_после_ткани','SUBSURF');smooth.levels=1;smooth.render_levels=1
solid=cloth.modifiers.new('Толщина_скатерти_2мм','SOLIDIFY');solid.thickness=.002;solid.offset=0
bpy.context.preferences.filepaths.save_version=0
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
print('DIAGONAL_SETUP_SAVED',flush=True)
with bpy.context.temp_override(scene=scene,object=cloth,active_object=cloth,point_cache=cache):
    result=bpy.ops.ptcache.bake(bake=True)
assert cache.is_baked
print('DIAGONAL_BAKED',result,flush=True)
scene.frame_set(80);bpy.context.view_layer.update()
assert blanket_mod.point_cache.is_baked and digest(blanket)==old_blanket
ev=cloth.evaluated_get(bpy.context.evaluated_depsgraph_get())
points=[ev.matrix_world@v.co for v in ev.data.vertices]
bounds=[[min(p[i] for p in points),max(p[i] for p in points)] for i in range(3)]
assert .02<bounds[2][0]<.45 and .53<bounds[2][1]<.70,bounds
assert len(cloth.data.vertices)==1024
print('DIAGONAL_BOUNDS',bounds,flush=True)

target=Vector((cloth.location.x,cloth.location.y,.38))
camdata=bpy.data.cameras.new('PreviewOnly_DiagonalCloth')
cam=bpy.data.objects.new('PreviewOnly_DiagonalCloth',camdata);scene.collection.objects.link(cam)
cam.location=(cloth.location.x+1.75,cloth.location.y-2.1,2.65)
cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
camdata.type='ORTHO';camdata.ortho_scale=2.65
saved_camera=scene.camera
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            sp=area.spaces.active
            sp.region_3d.view_location=target;sp.region_3d.view_distance=3.8
            sp.region_3d.view_rotation=cam.rotation_euler.to_quaternion();sp.region_3d.view_perspective='ORTHO'
            sp.shading.type='SOLID';sp.shading.color_type='MATERIAL'
        elif area.type=='OUTLINER' and hasattr(area.spaces.active,'filter_text'):
            area.spaces.active.filter_text=''
saved_rotation=cam.rotation_euler.copy();saved_location=cam.location.copy()
bpy.data.objects.remove(cam,do_unlink=True);bpy.data.cameras.remove(camdata)
scene.camera=saved_camera
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
(ROOT/'_work/diagonal_cloth_result.json').write_text(json.dumps({'angle':22,'frame':80,'cache_baked':cache.is_baked,'bounds':bounds,'blanket_unchanged':True,'blanket_digest':old_blanket},ensure_ascii=False,indent=2),encoding='utf8')

# Temporary review camera is deliberately not stored in the working scene.
camdata=bpy.data.cameras.new('PreviewOnly_DiagonalCloth')
cam=bpy.data.objects.new('PreviewOnly_DiagonalCloth',camdata);scene.collection.objects.link(cam)
cam.location=saved_location;cam.rotation_euler=saved_rotation
camdata.type='ORTHO';camdata.ortho_scale=2.65;scene.camera=cam
scene.render.engine='BLENDER_WORKBENCH'
scene.display.shading.light='STUDIO';scene.display.shading.color_type='MATERIAL'
scene.display.shading.show_shadows=True;scene.display.shading.show_cavity=True
scene.display.shading.cavity_type='BOTH';scene.display.shading.background_type='WORLD'
scene.world.color=(.20,.20,.20)
scene.render.resolution_x=1400;scene.render.resolution_y=1200;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.filepath=str(PREVIEW/'Скатерть_под_углом.png')
bpy.ops.render.render(write_still=True)
print('DIAGONAL_TABLECLOTH_READY',flush=True)
