import bpy, json
from mathutils import Vector
from pathlib import Path
OUT=Path(r'D:\polyg\_work')
data=[]
for ob in bpy.context.scene.objects:
    if ob.type!='MESH':continue
    verts=[list(ob.matrix_world@v.co) for v in ob.data.vertices]
    bounds=[[min(v[i] for v in verts),max(v[i] for v in verts)] for i in range(3)]
    adjacency={i:set() for i in range(len(verts))}
    for e in ob.data.edges:
        a,b=e.vertices;adjacency[a].add(b);adjacency[b].add(a)
    seen=set();parts=[]
    for start in adjacency:
        if start in seen:continue
        stack=[start];indices=[]
        while stack:
            n=stack.pop()
            if n in seen:continue
            seen.add(n);indices.append(n);stack.extend(adjacency[n]-seen)
        parts.append({'verts':len(indices),'bounds':[[min(verts[j][i] for j in indices),max(verts[j][i] for j in indices)] for i in range(3)]})
    record={'name':ob.name,'bounds':bounds,'parts':parts,'vertices':verts,'faces':[list(p.vertices) for p in ob.data.polygons]}
    data.append(record)
    print(ob.name,'BOUNDS',bounds,'PARTS',parts,flush=True)
(OUT/'geometry.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
scene=bpy.context.scene
scene.render.engine='BLENDER_WORKBENCH'
scene.render.resolution_x=1400;scene.render.resolution_y=1400;scene.render.resolution_percentage=100
scene.display.shading.light='STUDIO';scene.display.shading.color_type='RANDOM'
scene.display.shading.show_cavity=True;scene.display.shading.show_shadows=False
scene.display.shading.background_type='WORLD';scene.world.color=(.18,.18,.18)
camdata=bpy.data.cameras.new('AnalysisCamera');cam=bpy.data.objects.new('AnalysisCamera',camdata);scene.collection.objects.link(cam)
cam.location=(0,0,12);cam.rotation_euler=(0,0,0);camdata.type='ORTHO';camdata.ortho_scale=6.4;scene.camera=cam
scene.render.filepath=str(OUT/'original_top.png');bpy.ops.render.render(write_still=True)
