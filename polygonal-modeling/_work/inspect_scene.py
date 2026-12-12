import bpy, json
from pathlib import Path
out = Path(r'D:\polyg\_work')
out.mkdir(exist_ok=True)
data=[]
for ob in bpy.context.scene.objects:
    data.append({'name':ob.name, 'type':ob.type, 'location':list(ob.location), 'dimensions':list(ob.dimensions), 'vertices':len(ob.data.vertices) if ob.type=='MESH' else None})
(out/'scene_inventory.json').write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(data, ensure_ascii=False))
scene=bpy.context.scene
scene.render.engine='BLENDER_WORKBENCH'
scene.render.resolution_x=1400
scene.render.resolution_y=1000
scene.render.resolution_percentage=100
scene.display.shading.light='STUDIO'
scene.display.shading.color_type='MATERIAL'
scene.display.shading.show_shadows=True
scene.display.shading.show_cavity=True
scene.display.shading.background_type='WORLD'
scene.world.color=(0.12,0.12,0.12)
from mathutils import Vector
points=[ob.matrix_world@Vector(c) for ob in scene.objects if ob.type=='MESH' for c in ob.bound_box]
if points:
    lo=Vector(tuple(min(p[i] for p in points) for i in range(3)))
    hi=Vector(tuple(max(p[i] for p in points) for i in range(3)))
    center=(lo+hi)/2
    span=max(hi-lo)
    camdata=bpy.data.cameras.new('ReviewCamera')
    cam=bpy.data.objects.new('ReviewCamera',camdata)
    scene.collection.objects.link(cam)
    cam.location=center+Vector((1.1,-1.5,1.7))*span
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
    camdata.type='ORTHO'
    camdata.ortho_scale=span*1.65
    scene.camera=cam
    scene.render.filepath=str(out/'scene_overview.png')
    bpy.ops.render.render(write_still=True)
