import bpy,json,hashlib,struct
from pathlib import Path
from mathutils import Vector
ROOT=Path(r'D:\polyg');PREVIEW=ROOT/'Превью_игрового_макета'
scene=bpy.context.scene
cloths={ob.name:next((m for m in ob.modifiers if m.type=='CLOTH'),None) for ob in scene.objects if ob.type=='MESH'}
for name in ['Скатерть','Плед']:
    m=cloths[name]
    assert m is not None and m.point_cache.is_baked and m.point_cache.use_disk_cache
    assert (m.point_cache.frame_start,m.point_cache.frame_end)==(1,100)
    print('BAKED_CLOTH',name,m.point_cache.name,flush=True)
scene.frame_set(1)
cloth=bpy.data.objects['Плед']
def world_bounds(ob):
    ev=ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    points=[ev.matrix_world@v.co for v in ev.data.vertices]
    return [[min(p[i] for p in points),max(p[i] for p in points)] for i in range(3)]
start=world_bounds(cloth)
scene.frame_set(80);finish=world_bounds(cloth)
assert start[2][0]>1 and .18<finish[2][0]<.35 and .60<finish[2][1]<.70
print('BLANKET_REOPEN_VERIFIED',start,finish,flush=True)

cam=bpy.data.objects['Камера_плед']
cam.location=(-5.2,-1.25,3.30)
target=Vector((-2.72,-4.45,.48))
cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.ortho_scale=4.35
scene.camera=cam
bpy.ops.object.select_all(action='DESELECT')
cloth.select_set(True);bpy.context.view_layer.objects.active=cloth
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.region_3d.view_location=target
            space.region_3d.view_distance=5.6
            space.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
            space.region_3d.view_perspective='ORTHO'
            space.shading.type='SOLID';space.shading.color_type='MATERIAL'
        elif area.type=='OUTLINER':
            if hasattr(area.spaces.active,'filter_text'):area.spaces.active.filter_text=''
scene.render.filepath=str(PREVIEW/'Плед_на_кровати.png')
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
scene.render.engine='BLENDER_WORKBENCH'
scene.display.shading.light='STUDIO';scene.display.shading.color_type='MATERIAL'
scene.display.shading.show_shadows=True;scene.display.shading.show_cavity=True
scene.display.shading.cavity_type='BOTH';scene.display.shading.background_type='WORLD'
scene.world.color=(.20,.20,.20)
scene.render.resolution_x=1500;scene.render.resolution_y=1200;scene.render.resolution_percentage=100
bpy.ops.render.render(write_still=True)
print('FINAL_FILE_VERIFIED',flush=True)
