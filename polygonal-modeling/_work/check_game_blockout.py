import bpy,json,math
from collections import deque
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT=Path(r'D:\polyg');OUT=ROOT/'_work'
scene=bpy.context.scene
bpy.context.view_layer.update()
records=[]
for name in ['Кухня_нижние_тумбы','Кухня_навесные_шкафы','Кухня_столешница','Кровать_блок','Стены_и_пол_проходы_х1_5']:
    ob=bpy.data.objects[name];points=[ob.matrix_world@Vector(p) for p in ob.bound_box]
    print('BOUNDS',name,[[round(min(p[i] for p in points),3),round(max(p[i] for p in points),3)] for i in range(3)],'DIM',list(ob.dimensions),flush=True)
walls=bpy.data.objects['Стены_и_пол_проходы_х1_5']
bmverts=[walls.matrix_world@v.co for v in walls.data.vertices]
bvh=BVHTree.FromPolygons(bmverts,[list(p.vertices) for p in walls.data.polygons])
entries=json.loads(scene['doorway_measurements'])
for entry in entries:
    center=(entry['lo']+entry['hi'])/2
    width=entry['hi']-entry['lo']
    failures=[]
    for offset in [-width/2+.31,0,width/2-.31]:
        for z in [.15,.9,1.80]:
            start=Vector((center+offset,entry['plane']-.62,z)) if entry['axis']=='Y' else Vector((entry['plane']-.62,center+offset,z))
            direction=Vector((0,1,0)) if entry['axis']=='Y' else Vector((1,0,0))
            hit=bvh.ray_cast(start,direction,1.24)
            if hit[0] is not None:failures.append({'offset':offset,'z':z,'hit':list(hit[0])})
    rec={**entry,'wall_clearance_passed':not failures,'failures':failures}
    records.append(rec)
    print('PASSAGE',entry['name'],round(width,3),not failures,failures,flush=True)
bm=__import__('bmesh').new();bm.from_mesh(walls.data)
print('WALL_NONMANIFOLD_EDGES',sum(not e.is_manifold for e in bm.edges),flush=True);bm.free()
print('MESH_COUNT',sum(o.type=='MESH' for o in scene.objects),flush=True)
print('TRIANGLE_COUNT',sum(len(p.vertices)-2 for ob in scene.objects if ob.type=='MESH' for p in ob.data.polygons),flush=True)
(OUT/'game_validation.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
assert all(r['wall_clearance_passed'] for r in records)
assert len([ob for ob in scene.objects if ob.type=='CAMERA'])>=3
assert bpy.data.objects['Телевизор_экран'].parent==bpy.data.objects['Телевизор_корпус']

# Check circulation through the actual saved geometry with a 0.6 m player footprint.
def inside(tree,x,y,z):
    origin=Vector((x,y,z));direction=Vector((1,.000003,.000001));hits=0
    for _ in range(100):
        location,normal,index,distance=tree.ray_cast(origin,direction,50)
        if location is None:break
        hits+=1;origin=location+direction*.0001
    return hits%2==1

rectangles=[];precise=[]
for ob in scene.objects:
    if ob.type!='MESH' or ob==walls:continue
    if any(col.name.startswith(('07_','08_')) for col in ob.users_collection):continue
    verts=[ob.matrix_world@v.co for v in ob.data.vertices]
    lo=Vector(tuple(min(v[i] for v in verts) for i in range(3)))
    hi=Vector(tuple(max(v[i] for v in verts) for i in range(3)))
    if hi.z<.20 or lo.z>1.80:continue
    if ob.name=='Душевая_блок':
        precise.append((lo,hi,BVHTree.FromPolygons(verts,[list(p.vertices) for p in ob.data.polygons])))
    else:rectangles.append((lo.x,hi.x,lo.y,hi.y))

R=.30
def walkable(x,y):
    if inside(bvh,x,y,.93):return False
    close=bvh.find_nearest(Vector((x,y,.93)))
    if close[0] is not None and close[3]<R:return False
    floor=bvh.ray_cast(Vector((x,y,.10)),Vector((0,0,-1)),.65)
    if floor[0] is None:return False
    for xlo,xhi,ylo,yhi in rectangles:
        dx=max(xlo-x,0,x-xhi);dy=max(ylo-y,0,y-yhi)
        if dx*dx+dy*dy<R*R:return False
    for lo,hi,tree in precise:
        if not (lo.x-R<x<hi.x+R and lo.y-R<y<hi.y+R):continue
        if inside(tree,x,y,.93):return False
        hit=tree.find_nearest(Vector((x,y,.93)))
        if hit[0] is not None and hit[3]<R:return False
    return True

step=.14;nx=103;ny=91;x0=-7.10;y0=-6.33
free=set()
for ix in range(nx):
    for iy in range(ny):
        if walkable(x0+ix*step,y0+iy*step):free.add((ix,iy))
def nearest(point):
    return min(free,key=lambda g:(x0+g[0]*step-point[0])**2+(y0+g[1]*step-point[1])**2)
start=nearest((-.12,-2.10));reachable={start};queue=deque([start])
while queue:
    x,y=queue.popleft()
    for neighbor in [(x+1,y),(x-1,y),(x,y+1),(x,y-1)]:
        if neighbor in free and neighbor not in reachable:reachable.add(neighbor);queue.append(neighbor)
targets={'Гостиная':(-.12,2.4),'Спальня':(-3,-1.8),'Балкон':(-5.5,3),'Душевая':(1.2,-4.6),'Санузел':(5.2,-4.6),'Выход':(1.65,5.45)}
navigation=[]
for name,point in targets.items():
    cell=nearest(point);actual=(x0+cell[0]*step,y0+cell[1]*step)
    error=math.dist(actual,point)
    passed=cell in reachable and error<.65
    navigation.append({'room':name,'connected':passed,'reference_point':point,'nearest_walkable':actual,'offset':error})
    print('NAV',name,passed,round(error,3),flush=True)
print('NAV_CELLS',len(reachable),'OF',len(free),flush=True)
(OUT/'game_navigation.json').write_text(json.dumps(navigation,ensure_ascii=False,indent=2),encoding='utf-8')
assert all(n['connected'] for n in navigation),navigation
print('PLAYER_CIRCULATION_VALIDATED',flush=True)
print('VALIDATED',flush=True)
