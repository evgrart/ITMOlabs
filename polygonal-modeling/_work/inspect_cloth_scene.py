import bpy, json
from mathutils import Vector
from pathlib import Path
out=Path(r'D:\polyg\_work')
scene=bpy.context.scene
records=[]
for ob in scene.objects:
    if ob.type!='MESH':continue
    if any(x in ob.name for x in ['Кровать','подушка','Скатерть','Плед']):
        points=[ob.matrix_world@Vector(p) for p in ob.bound_box]
        rec={'name':ob.name,'location':list(ob.location),'scale':list(ob.scale),'bounds':[[min(p[i] for p in points),max(p[i] for p in points)] for i in range(3)],'vertices':len(ob.data.vertices),'materials':[m.name if m else None for m in ob.data.materials],'modifiers':[]}
        for m in ob.modifiers:
            r={'name':m.name,'type':m.type}
            if m.type=='CLOTH':
                cache=m.point_cache
                r.update(baked=cache.is_baked,cache_disk=cache.use_disk_cache,cache_name=cache.name,index=cache.index,start=cache.frame_start,end=cache.frame_end,settings={key:getattr(m.settings,key) for key in ['quality','mass','tension_stiffness','compression_stiffness','shear_stiffness','bending_stiffness','air_damping']},collisions={key:getattr(m.collision_settings,key) for key in ['use_collision','distance_min','collision_quality','use_self_collision']})
            rec['modifiers'].append(r)
        records.append(rec)
print('SCENE_FRAME',scene.frame_current,flush=True)
print(json.dumps(records,ensure_ascii=False,indent=2),flush=True)
(out/'cloth_scene_before.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
clothprops=bpy.types.ClothSettings.bl_rna.properties
print('CLOTH_PROPERTIES',[p.identifier for p in clothprops],flush=True)
