from pathlib import Path

import bpy
from mathutils import Vector


scene = bpy.context.scene
camera = bpy.data.objects['Защита · общий вид']
architecture = bpy.data.objects['Стены_и_пол_проходы_х1_5']
rotation = camera.rotation_euler.to_quaternion()
right = rotation @ Vector((1, 0, 0))
up = rotation @ Vector((0, 1, 0))
points = [architecture.matrix_world @ v.co - camera.location for v in architecture.data.vertices]
xs = [v.dot(right) for v in points]
ys = [v.dot(up) for v in points]
camera.location += right * ((min(xs) + max(xs)) / 2) + up * ((min(ys) + max(ys)) / 2)
aspect = scene.render.resolution_x / scene.render.resolution_y
camera.data.ortho_scale = max(max(xs) - min(xs), (max(ys) - min(ys)) * aspect) * 1.10

bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
scene.camera = camera
scene.render.filepath = str(Path(bpy.data.filepath).parent / 'Рендеры' / '01_Общий_вид.png')
bpy.ops.render.render(write_still=True)
print('FULL_OVERVIEW_READY', round(camera.data.ortho_scale, 2), flush=True)
