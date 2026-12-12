from pathlib import Path
import hashlib

import bpy


scene = bpy.context.scene
assert scene.frame_current == 80
assert scene.render.engine == 'CYCLES'
assert len([o for o in scene.objects if o.type == 'LIGHT' and o.data.energy > 0]) == 7
assert len([o for o in scene.objects if o.type == 'CAMERA' and o.name.startswith('Защита')]) == 3

for name in ['Сансевиерия · изогнутые листья', 'Кактус · ребристые стебли']:
    obj = bpy.data.objects[name]
    assert obj.type == 'MESH' and len(obj.data.polygons) > 1000 and len(obj.data.materials) == 4
    print('ORGANIC', name, len(obj.data.polygons), flush=True)

for name in ['Скатерть', 'Плед']:
    obj = bpy.data.objects[name]
    mod = next(m for m in obj.modifiers if m.type == 'CLOTH')
    assert mod.point_cache.is_baked and mod.point_cache.use_disk_cache
    scene.frame_set(1)
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    start_z = max((ev.matrix_world @ v.co).z for v in ev.data.vertices)
    scene.frame_set(80)
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    final_z = max((ev.matrix_world @ v.co).z for v in ev.data.vertices)
    assert start_z > final_z + .2, (name, start_z, final_z)
    assert .53 < final_z < .7, (name, final_z)
    print('CLOTH_ON_DISK', name, round(start_z, 3), round(final_z, 3), flush=True)

output = Path(bpy.data.filepath).parent
relative_cache = 'blendcache_' + Path(bpy.data.filepath).stem
source_cache = output.parent / relative_cache
target_cache = output / relative_cache
originals = list(source_cache.glob('*.bphys'))
assert len(originals) == 200 and len(list(target_cache.glob('*.bphys'))) == 200
for original in originals:
    assert hashlib.sha256(original.read_bytes()).digest() == hashlib.sha256((target_cache / original.name).read_bytes()).digest()
print('VERIFIED', flush=True)
