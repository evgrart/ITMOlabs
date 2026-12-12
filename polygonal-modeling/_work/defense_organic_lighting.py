import math
import random
from pathlib import Path

import bpy
from mathutils import Vector


OUTPUT = Path(r'D:\polyg\Локация_для_защиты')
scene = bpy.context.scene
scene.frame_set(80)
props = bpy.data.collections['04_Предметы']
lighting = bpy.data.collections['05_Свет']
cameras = bpy.data.collections['06_Камеры']


def material(name, color, roughness=.55, subsurface=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = mat.diffuse_color
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Subsurface Weight'].default_value = subsurface
    return mat


class Forms:
    def __init__(self):
        self.verts = []
        self.faces = []
        self.slots = []

    def face(self, indices, slot):
        self.faces.append(indices)
        self.slots.append(slot)

    def rings(self, rings, face_slot, cap_slot=None):
        size = len(rings[0])
        first = len(self.verts)
        for ring in rings:
            self.verts.extend(ring)
        for row in range(len(rings) - 1):
            base = first + row * size
            for col in range(size):
                a = base + col
                b = base + (col + 1) % size
                self.face((a, b, b + size, a + size), face_slot(row, col))
        if cap_slot is not None:
            self.face(tuple(first + i for i in reversed(range(size))), cap_slot)
            last = first + (len(rings) - 1) * size
            self.face(tuple(last + i for i in range(size)), cap_slot)

    def object(self, name, position, materials, group=props):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts, [], self.faces)
        mesh.update()
        for mat in materials:
            mesh.materials.append(mat)
        for poly, slot in zip(mesh.polygons, self.slots):
            poly.material_index = slot
            poly.use_smooth = len(poly.vertices) == 4
        obj = bpy.data.objects.new(name, mesh)
        group.objects.link(obj)
        obj.location = position
        return obj


def lathe(profile, segments, cx=0, cy=0):
    return [[(cx + radius * math.cos(2 * math.pi * j / segments),
              cy + radius * math.sin(2 * math.pi * j / segments), z)
             for j in range(segments)] for radius, z in profile]


soil = material('Органика · грунт', (.060, .032, .018), .96)
concrete = material('Сансевиерия · матовое кашпо', (.56, .53, .46), .81)
terracotta = material('Кактус · терракота', (.39, .115, .052), .76)


def pot(name, position, radius, height, surface):
    form = Forms()
    profile = [(radius*.70, .01), (radius*.76, .01), (radius*.82, height*.18),
               (radius*.98, height*.85), (radius, height*.91), (radius, height*.98),
               (radius*.96, height), (radius*.85, height), (radius*.82, height*.89),
               (radius*.75, height*.29), (radius*.04, height*.24)]
    form.rings(lathe(profile, 40), lambda row, col: 0, cap_slot=0)
    form.rings(lathe([(radius*.80, height*.79), (radius*.82, height*.88)], 40),
               lambda row, col: 1, cap_slot=1)
    return form.object(name, position, [surface, soil])


old_pot = bpy.data.objects['Растение_кашпо']
plant_position = (old_pot.location.x, old_pot.location.y, 0.0)
for obj in list(props.objects):
    if obj.name == 'Растение_кашпо' or obj.name.startswith('Растение_лист'):
        bpy.data.objects.remove(obj, do_unlink=True)

leaf_materials = [
    material('Сансевиерия · зелёная ткань листа', (.065, .205, .085), .47, .06),
    material('Сансевиерия · светлые полосы', (.16, .32, .112), .50, .06),
    material('Сансевиерия · край листа', (.34, .43, .105), .52, .06),
    material('Сансевиерия · тёмные полосы', (.048, .15, .065), .48, .06),
]
leaves = Forms()
rng = random.Random(29)
for i in range(11):
    angle = i * 2.39996
    radial = Vector((math.cos(angle), math.sin(angle), 0))
    tangent = Vector((-radial.y, radial.x, 0))
    height = rng.uniform(.47, .95) + (.17 if i < 3 else 0)
    bend = rng.uniform(.09, .29) * (0.53 if i < 3 else 1)
    width = rng.uniform(.047, .084)
    twist = rng.uniform(-.45, .55)
    rings = []
    for row in range(17):
        t = row / 16
        center = radial * (.026 + bend * t**1.65) + tangent * (.022 * math.sin(t * math.pi))
        center.z = .355 + height * t
        yaw = angle + twist * t
        across = Vector((-math.sin(yaw), math.cos(yaw), .09 * t))
        face = Vector((-math.cos(yaw), -math.sin(yaw), 0))
        taper = max(.027, math.sin(math.pi * (.12 + .88 * t))**.78)
        ring = []
        for j in range(12):
            cross = 2 * math.pi * j / 12
            point = center + across * (math.cos(cross) * width * taper)
            point += face * (math.sin(cross) * .013 * taper + math.cos(cross)**2 * .013 * taper)
            ring.append(tuple(point))
        rings.append(ring)

    def leaf_slot(row, col):
        if col in (0, 5, 6, 11):
            return 2
        return (0, 1, 0, 3, 0, 0, 1)[(row + i * 3 + col // 3) % 7]

    leaves.rings(rings, leaf_slot, cap_slot=0)
plant = leaves.object('Сансевиерия · изогнутые листья', plant_position, leaf_materials)
pot('Сансевиерия · кашпо', plant_position, .218, .405, concrete)

cactus_green = material('Кактус · рёбра', (.105, .237, .099), .57, .07)
cactus_dark = material('Кактус · борозды', (.057, .128, .050), .64, .07)
areole_mat = material('Кактус · ареолы', (.55, .40, .19), .79)
spine_mat = material('Кактус · колючки', (.68, .53, .32), .81)
cactus = Forms()
cactus_position = (-4.65, -4.53, 0.0)


def ribbed_stem(path, radius, ribs, phase):
    rings = []
    frames = []
    for i, (x, y, z, taper) in enumerate(path):
        prev, nxt = Vector(path[max(i - 1, 0)][:3]), Vector(path[min(i + 1, len(path) - 1)][:3])
        axis = (nxt - prev).normalized()
        right = Vector((0, 1, 0)).cross(axis).normalized()
        front = axis.cross(right).normalized()
        center = Vector((x, y, z))
        ring = []
        for j in range(ribs * 6):
            a = j * math.tau / (ribs * 6) + phase
            ray = math.cos(a) * right + math.sin(a) * front
            ridge = .82 + .18 * math.cos(j * math.tau / 6)
            ring.append(tuple(center + ray * (radius * taper * ridge)))
        rings.append(ring)
        frames.append((center, right, front, taper))
    cactus.rings(rings, lambda row, col: 1 if col % 6 in (2, 3) else 0, cap_slot=0)
    for row in range(2, len(path) - 3, 3):
        center, right, front, taper = frames[row]
        for rib in range(ribs):
            a = rib * math.tau / ribs + phase
            ray = math.cos(a) * right + math.sin(a) * front
            side = -math.sin(a) * right + math.cos(a) * front
            root = center + ray * (radius * taper + .001)
            first = len(cactus.verts)
            cactus.verts.extend([tuple(root + ray * .003 + ax * .007) for ax in (side, -side, Vector((0, 0, 1)), Vector((0, 0, -1)))])
            cactus.face((first, first+2, first+1, first+3), 2)
            for direction in [-1, 1]:
                tip = root + ray * .021 + side * (.008 * direction) + Vector((0, 0, .009))
                first = len(cactus.verts)
                cactus.verts.extend([tuple(root + side*.0015), tuple(root - side*.0015), tuple(tip)])
                cactus.face((first, first+1, first+2), 3)


def interpolate_path(points):
    return [tuple((1-t)*a+t*b for a,b in zip(start,end))
            for start,end in zip(points,points[1:]) for t in (0, .25, .50, .75)] + [points[-1]]


ribbed_stem(interpolate_path([(0,0,.29,.80),(-.012,0,.44,1),(-.028,.005,.68,1),
                             (-.034,.015,.94,.98),(-.019,.024,1.16,.83),
                             (-.007,.027,1.23,.56),(0,.03,1.26,.04)]), .145, 8, .13)
ribbed_stem(interpolate_path([(-.10,0,.55,.72),(-.22,-.015,.58,1),(-.34,-.03,.68,1),
                             (-.38,-.027,.85,.96),(-.37,-.012,1.01,.70),(-.36,-.012,1.05,.05)]), .093, 7, .27)
ribbed_stem(interpolate_path([(.08,.02,.71,.65),(.20,.025,.75,1),(.29,.034,.84,1),
                             (.32,.041,.99,.94),(.31,.044,1.11,.63),(.31,.046,1.14,.04)]), .079, 7, .38)
cactus_obj = cactus.object('Кактус · ребристые стебли', cactus_position,
                           [cactus_green, cactus_dark, areole_mat, spine_mat])
pot('Кактус · терракотовый горшок', cactus_position, .267, .332, terracotta)

# Assign the unsurfaced tablecloth a neutral material while retaining its mesh and cache.
cloth = bpy.data.objects['Скатерть']
if not len(cloth.data.materials):
    cloth.data.materials.append(material('Скатерть · светлая ткань', (.70, .67, .56), .90, .02))
for polygon in cloth.data.polygons:
    polygon.use_smooth = True
if not any(m.type == 'SUBSURF' for m in cloth.modifiers):
    smoothing = cloth.modifiers.new('Сглаживание после расчёта ткани', 'SUBSURF')
    smoothing.levels = smoothing.render_levels = 1
if not any(m.type == 'SOLIDIFY' for m in cloth.modifiers):
    edge = cloth.modifiers.new('Толщина ткани', 'SOLIDIFY')
    edge.thickness = .002

for name, color in {
    'Блокинг · стены': (.48,.46,.41),
    'Блокинг · пол': (.29,.28,.26),
    'Блокинг · тёмные детали': (.039,.051,.056),
}.items():
    surface = bpy.data.materials.get(name)
    if surface:
        surface.diffuse_color = (*color, 1)
        surface.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value = (*color, 1)


def setup_area(name, position, target, power, size, color):
    light = bpy.data.objects.get(name)
    if light is None:
        light = bpy.data.objects.new(name, bpy.data.lights.new(name, 'AREA'))
        lighting.objects.link(light)
    light.location = position
    light.rotation_euler = (Vector(target) - light.location).to_track_quat('-Z', 'Y').to_euler()
    light.data.energy = power
    light.data.size = size
    light.data.color = color
    return light


scene.world.use_nodes = True
world_shader = scene.world.node_tree.nodes.get('Background')
world_shader.inputs[0].default_value = (.31, .36, .44, 1)
world_shader.inputs[1].default_value = .42
setup_area('Дневной_свет', (-4.32, 3.65, 2.85), (-.8, 3.75, .55), 510, 3.0, (.80,.89,1))
setup_area('Свет_потолочный', (5.40, 2.93, 2.55), (5.25, 2.94, .1), 230, .80, (1,.79,.60))
setup_area('Свет_торшер', (-3.78, 2.05, 1.46), (-3.1, 2.35, .15), 52, .34, (1,.75,.50))
setup_area('Свет · окно спальни', (-5.58,-4.10,2.4), (-2.15,-3.98,.45), 220, 2.5, (.79,.89,1))
setup_area('Свет · заполнение гостиной', (.42, 2.5, 3.05), (-1.0, 4.7, .9), 270, 4.4, (1,.90,.76))
setup_area('Свет · заполнение спальни', (-1.5,-2.62,3.0), (-3.3,-4.73,.45), 140, 2.6, (1,.88,.72))
setup_area('Свет · общий мягкий', (1.0, -1.0, 8.0), (0,0,0), 1250, 10.0, (.87,.92,1))


def camera(name, position, target, lens=None, ortho=None):
    obj = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    cameras.objects.link(obj)
    obj.location = position
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()
    obj.data.clip_start = .05
    obj.data.clip_end = 200
    if ortho:
        obj.data.type = 'ORTHO'
        obj.data.ortho_scale = ortho
    else:
        obj.data.lens = lens
    return obj


overview = camera('Защита · общий вид', (12.0, -9.4, 31.0), (0, .12, .70), ortho=22.3)
living = camera('Защита · гостиная', (-.06, 1.28, 1.96), (-1.95, 4.75, 1.18), lens=23)
bedroom = camera('Защита · спальня', (-1.43, -1.73, 2.22), (-3.73, -4.60, .70), lens=25)

scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 40
scene.cycles.adaptive_threshold = .035
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 5
scene.render.resolution_x = 1320
scene.render.resolution_y = 990
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.view_settings.view_transform = 'AgX'
scene.view_settings.exposure = -.35

bpy.ops.object.select_all(action='DESELECT')
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.region_3d.view_location = (0, .05, .70)
            space.region_3d.view_distance = 21
            space.region_3d.view_rotation = overview.rotation_euler.to_quaternion()
            space.region_3d.view_perspective = 'ORTHO'
            space.overlay.show_extras = False
        elif area.type == 'OUTLINER' and hasattr(area.spaces.active, 'filter_text'):
            area.spaces.active.filter_text = ''

scene.camera = living
scene.render.filepath = '//Рендеры/02_Гостиная.png'
scene['Модели_органической_формы'] = 'Сансевиерия, кактус'
for name in ['Плед', 'Скатерть']:
    mod = next(m for m in bpy.data.objects[name].modifiers if m.type == 'CLOTH')
    assert mod.point_cache.is_baked and mod.point_cache.use_disk_cache
    assert len(bpy.data.objects[name].evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices) >= 1024
assert len(plant.data.polygons) > 1000 and len(cactus_obj.data.polygons) > 1500

bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT / 'Комнаты_артема_игровой_блокинг.blend'))
print('DEFENSE_SCENE_SAVED', flush=True)

for cam, name in [(overview, '01_Общий_вид'), (living, '02_Гостиная'), (bedroom, '03_Спальня')]:
    scene.camera = cam
    scene.render.filepath = str(OUTPUT / 'Рендеры' / (name + '.png'))
    bpy.ops.render.render(write_still=True)
    print('RENDER_READY', name, flush=True)
