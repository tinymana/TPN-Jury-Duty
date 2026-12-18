"""Turns one of the Jury Duty sets into a web set with its Cycles light baked in. The crest in court and the story wall in the lounge become live displays. Lamps, window and shelf lights glow by themselves.
   python -I tools/export_set.py Jury_Duty_Court.blend work/court court 3072 40
   python -I tools/export_set.py Jury_Duty_Lounge.blend work/lounge lounge 4096 32"""
import bpy, sys, os, time, math, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blend_common import select
from mathutils import Vector
src, out, kind = sys.argv[1:4]; SIZE, SPP = int(sys.argv[4]), int(sys.argv[5]); court = kind == 'court'
os.makedirs(out, exist_ok=True); bpy.ops.wm.open_mainfile(filepath=os.path.abspath(src), use_scripts=False); S = bpy.context.scene; D = bpy.data; O = D.objects; mat = lambda o: o.data.materials[0].name if o.data and getattr(o.data, 'materials', None) else ''
host = set(D.collections['Judge Grudge'].all_objects); logo = O['Jury Duty' if court else 'Jury Duty | Library']; words = {logo} | (set() if court else {O['Segment'], O['Headline']})
def fam(o):
    while o: yield o.name; o = o.parent
moves = {o for o in host if 'Gavel arm' in fam(o)}                           # the gavel and the arm that swings it cast their own shadows
L = []
for o in S.objects:
    if o.type == 'LIGHT': q = o.matrix_world.to_quaternion() @ Vector((0, 0, -1)); L.append(dict(type=o.data.type, e=o.data.energy, c=list(o.data.color), p=[round(x, 3) for x in o.matrix_world.translation], d=[round(x, 3) for x in q], size=getattr(o.data, 'size', 0)))
L.sort(key=lambda l: -l['e'] / (1 + (Vector(l['p']) - Vector((0 if court else 1.18, -.3, 2.2))).length ** 2)); ctl = O['Grudge | CONTROLS']
b = [logo.matrix_world @ Vector(c) for c in logo.bound_box]; box = [[round(min(v[i] for v in b), 4) for i in range(3)], [round(max(v[i] for v in b), 4) for i in range(3)]]
if court: back = next(o for o in D.collections['Courtroom | Crest'].objects if mat(o) == 'Midnight'); m = .045
else: back = next(o for o in D.collections['Library | Story wall'].objects if mat(o) == 'Story screen'); m = .05
b = [back.matrix_world @ Vector(c) for c in back.bound_box]; x0, x1, z0, z1, y = min(v.x for v in b) + m, max(v.x for v in b) - m, min(v.z for v in b) + m, max(v.z for v in b) - m, min(v.y for v in b) - .012
cams = [dict(name=o.name, p=[round(x, 4) for x in o.matrix_world.translation], d=[round(x, 5) for x in o.matrix_world.to_quaternion() @ Vector((0, 0, -1))], lens=round(o.data.lens, 2)) for o in sorted((o for o in S.objects if o.type == 'CAMERA'), key=lambda o: o.name)]
json.dump(dict(lamps=[l for l in L if l['e'] > 20][:6], small=[l for l in L if l['e'] <= 20], cams=cams, host=[round(x, 3) for x in ctl.location], screen=[round(v, 4) for v in (x0, x1, z0, z1, y)], logo=box), open(os.path.join(out, 'stage.json'), 'w')); print(cams, (x0, x1, z0, z1, y), box, flush=True)
if not os.path.exists(os.path.join(os.path.dirname(out), 'logo.png')): im = next(i for i in D.images if i.packed_file); open(os.path.join(os.path.dirname(out), 'logo.png'), 'wb').write(im.packed_file.data)
S.render.engine = 'CYCLES'; S.cycles.device = 'CPU'; S.cycles.use_denoising = True
for o in words | host: o.hide_render = True
cam = O.new('ENV', D.cameras.new('ENV')); S.collection.objects.link(cam); cam.location = (ctl.location.x, -2.4, 2.1); cam.rotation_euler = (math.pi / 2, 0, 0); cam.data.type = 'PANO'; cam.data.panorama_type = 'EQUIRECTANGULAR'
S.camera = cam; S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = 512, 256, 100; S.cycles.samples = 96; S.render.image_settings.file_format = 'HDR'; S.render.filepath = os.path.join(out, 'env.hdr'); bpy.ops.render.render(write_still=True)
for o in host: o.hide_render = '| nap' in o.name or o.name.startswith(('Flyaway', 'Fleece', 'Whiskers')) or o in moves      # he stays for the bake, so his soft shadow is on the chair and the bench
def merge(obs, name):
    for o in obs:
        if o.data.users > 1: o.data = o.data.copy()
        if o.type == 'CURVE': o.data.bevel_resolution = min(3, o.data.bevel_resolution)
    select(obs); bpy.ops.object.convert(target='MESH'); obs = list(bpy.context.selected_objects); select(obs); bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM'); select(obs); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True); select(obs)
    if len(obs) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = o.data.name = name; return o
parts = {'SET': [], 'GLOW': []}; GL = {'Ivory glass', 'Daylight'}
for o in list(S.objects):
    if o.type in ('MESH', 'CURVE', 'FONT') and o not in host and o not in words: parts['GLOW' if mat(o) in GL else 'SET'].append(o)
P = {k: merge(v, k) for k, v in parts.items()}; SET = P['SET']; print({k: len(o.data.polygons) for k, o in P.items()}, flush=True)
# faces nobody can ever see don't get a place on the light map
import bmesh
cams_ = [Vector(c['p']) for c in cams] + [Vector((0, -7, 4.2)), Vector((-3, -7, 2.2)), Vector((4, -7, 2.2))]; bm = bmesh.new(); bm.from_mesh(SET.data); dead = [f for f in bm.faces if all((c - f.calc_center_median()).dot(f.normal) < 0 for c in cams_)]; print('hidden faces', len(dead), 'of', len(bm.faces)); bmesh.ops.delete(bm, geom=dead, context='FACES_ONLY'); bm.to_mesh(SET.data); bm.free()
for o in P.values():
    for l in list(o.data.uv_layers): o.data.uv_layers.remove(l)
uv = SET.data.uv_layers.new(name='LM'); SET.data.uv_layers.active = uv; uv.active_render = True
select([SET]); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.0006, area_weight=0., scale_to_bounds=False); bpy.ops.object.mode_set(mode='OBJECT'); print('unwrapped', len(SET.data.polygons), flush=True)
img = D.images.new('BAKE', SIZE, SIZE, float_buffer=True, alpha=False); img.colorspace_settings.name = 'Non-Color'; mine = []
for m in SET.data.materials:
    q = m.node_tree.nodes.new('ShaderNodeTexImage'); q.image = img; mine.append((m, q))
    for x in m.node_tree.nodes: x.select = False
    q.select = True; m.node_tree.nodes.active = q
S.cycles.samples = SPP; S.cycles.use_adaptive_sampling = False; S.cycles.max_bounces = 5; S.cycles.diffuse_bounces = 3; S.cycles.sample_clamp_indirect = 3; S.render.bake.margin = 6; S.render.bake.use_pass_direct = S.render.bake.use_pass_indirect = S.render.bake.use_pass_color = True
t = time.time(); select([SET]); bpy.ops.object.bake(type='DIFFUSE'); print('bake', round(time.time() - t), 's', flush=True)
a = np.empty(SIZE * SIZE * 4, np.float32); img.pixels.foreach_get(a); np.save(os.path.join(out, 'bake.npy'), a.reshape(SIZE, SIZE, 4)[::-1, :, :3].astype(np.float16))
for m, q in mine: m.node_tree.nodes.remove(q)
for m in D.materials:
    b = m.node_tree and next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if b:
        for i in b.inputs:
            for l in list(i.links): m.node_tree.links.remove(l)
me = D.meshes.new('SCREEN'); me.from_pydata([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], [], [(0, 1, 2, 3)]); u = me.uv_layers.new(name='UV')
for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))): u.data[i].uv = c
sc = O.new('SCREEN_WALL', me); S.collection.objects.link(sc); me.materials.append(D.materials.new('Screen'))
select([*P.values(), sc]); bpy.ops.export_scene.gltf(filepath=os.path.join(out, 'set_raw.glb'), export_format='GLB', use_selection=True, export_animations=False, export_yup=True, export_normals=True, export_texcoords=True, export_materials='EXPORT', export_image_format='NONE'); print('done', flush=True)
