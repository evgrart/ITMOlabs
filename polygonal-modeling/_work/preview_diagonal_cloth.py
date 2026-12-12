import bpy
from pathlib import Path
from mathutils import Vector
ROOT=Path(r'D:\polyg');scene=bpy.context.scene
cloth=bpy.data.objects['Скатерть'];scene.frame_set(80)
target=Vector((cloth.location.x,cloth.location.y,.38))
position=Vector((-1.00,4.90,2.45))
rotation=(target-position).to_track_quat('-Z','Y').to_euler()
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.region_3d.view_location=target;space.region_3d.view_distance=3.2
            space.region_3d.view_rotation=rotation.to_quaternion();space.region_3d.view_perspective='ORTHO'
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
data=bpy.data.cameras.new('ReviewOnly');cam=bpy.data.objects.new('ReviewOnly',data);scene.collection.objects.link(cam)
cam.location=position;cam.rotation_euler=rotation;data.type='ORTHO';data.ortho_scale=2.35
scene.camera=cam
scene.render.engine='BLENDER_WORKBENCH';scene.display.shading.light='STUDIO'
scene.display.shading.color_type='MATERIAL';scene.display.shading.show_shadows=False
scene.display.shading.show_cavity=True;scene.display.shading.cavity_type='BOTH'
scene.display.shading.background_type='WORLD';scene.world.color=(.20,.20,.20)
scene.render.resolution_x=1400;scene.render.resolution_y=1200;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.filepath=str(ROOT/'Превью_игрового_макета'/'Скатерть_под_углом.png')
bpy.ops.render.render(write_still=True)
print('CLEAN_PREVIEW_READY',flush=True)
