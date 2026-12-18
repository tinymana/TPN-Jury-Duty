"""Turns Judge Grudge into a jointed web model. Every control in the Blender file comes along: Talk, Blink, Nod, Turn, Tilt, Side eye, Brow, Skeptic and Gavel. The same numbers that drive them there go into host.json.
   python -I tools/export_host.py Jury_Duty_Court.blend work            all of him, with the gavel arm
   python -I tools/export_host.py Jury_Duty_Lounge.blend work lounge    just the body he has in the armchair. The head is the same one"""
import bpy, bmesh, sys, os, random, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blend_common import select, flatten
from mathutils import Matrix
src, out = sys.argv[1:3]; lounge = sys.argv[3:] == ['lounge']; os.makedirs(out, exist_ok=True); bpy.ops.wm.open_mainfile(filepath=os.path.abspath(src), use_scripts=False); S = bpy.context.scene; D = bpy.data.objects; flatten()
ctl = D['Grudge | CONTROLS']
for k in list(ctl.keys()):
    if isinstance(ctl[k], float): ctl[k] = 0.
ctl.update_tag(); S.frame_set(S.frame_current); bpy.context.view_layer.update(); JN = {'Grudge | Head': 'Head', 'Brow': 'Brow_L', 'Brow.001': 'Brow_R', 'Gaze': 'Gaze_L', 'Gaze.001': 'Gaze_R', 'Lid': 'Lid_L', 'Lid.001': 'Lid_R', 'Gavel arm': 'GavelArm', 'Wrist roll': 'WristRoll'}; INFO = {'drive': {}, 'rest': {}}
for o in list(D):                                                           # write the drivers down, then freeze everything at zero
    if o.animation_data and o.name in JN:
        for d in o.animation_data.drivers: e = d.driver.expression; INFO['drive'].setdefault(JN[o.name], []).append([d.data_path, d.array_index, e, d.driver.variables[0].targets[0].data_path[2:-2]])
    if o.animation_data: m = o.matrix_basis.copy(); o.animation_data_clear(); o.matrix_basis = m
    if o.type == 'MESH' and o.data.shape_keys and o.data.shape_keys.animation_data: o.data.shape_keys.animation_data_clear()
ctl.location = (0, 0, 0); bpy.context.view_layer.update(); base = lambda n: n.split(' | nap')[0].split('.')[0].strip()
def fam(o):
    while o: yield o.name; o = o.parent
geo = [o for o in bpy.data.collections['Judge Grudge'].all_objects if o.type in ('MESH', 'CURVE') and not o.hide_render and not (lounge and 'Grudge | Head' in fam(o))]
J, NM = {}, {ctl.name: 'Root'}
for n, j in JN.items():
    if n not in D or lounge: continue
    o = D[n]; p = o.parent
    while p and p.name not in JN and p != ctl: p = p.parent
    e = D.new('J_' + j, None); S.collection.objects.link(e); J[n] = e; e['p'] = p.name
root = D.new('J_Root', None); S.collection.objects.link(root)
for n, e in J.items(): e.parent = root if e['p'] == ctl.name else J[e['p']]
for n, e in sorted(J.items(), key=lambda x: len(list(fam(D[x[0]])))): e.matrix_world = D[n].matrix_world.copy(); bpy.context.view_layer.update(); o = D[n]; INFO['rest'][JN[n]] = dict(e=[round(x, 5) for x in o.rotation_euler], l=[round(x, 5) for x in o.location], pi=o.matrix_parent_inverse != Matrix())
def shaped(n):
    o = D[n]; K = o.data.shape_keys; L = []
    for v in (0., 1.): K.key_blocks['Speak'].value = v; K.update_tag(); bpy.context.view_layer.update(); L.append(bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())))
    assert len(L[0].vertices) == len(L[1].vertices); new = D.new(n + ' web', L[0]); S.collection.objects.link(new); mw = o.matrix_world.copy(); new.shape_key_add(name='Rest', from_mix=False); kb = new.shape_key_add(name='Speak', from_mix=False); co = [0.] * (3 * len(L[1].vertices)); L[1].vertices.foreach_get('co', co); kb.data.foreach_set('co', co)
    new['mat'] = o.data.materials[0].name; geo.remove(o); new.data.polygons.foreach_set('use_smooth', [True] * len(new.data.polygons)); new.parent = J['Grudge | Head']; new.matrix_parent_inverse = Matrix(); new.matrix_world = mw; new.name = new.data.name = f"mouth~{new['mat'].replace(' ', '_')}~Head"; return new
mouth = [] if lounge else [shaped('Grudge | ' + n) for n in ('Chin', 'Mouth', 'Tongue')]
HAIR = ('Whiskers', 'Flyaway', 'Combed undercoat', 'Thatch')
def home(o):
    for n in fam(o):
        if n in J: return J[n]
    return root
kinds = {o.name: 'nap' if '| nap' in o.name or base(o.name) == 'Fleece' else 'hair' if base(o.name) in HAIR else 'lid' if base(o.name) == 'Lid' else 'body' for o in geo}; mats = {o.name: o.data.materials[0].name for o in geo}; to = {o.name: home(o) for o in geo}
for o in geo:
    if o.data.users > 1: o.data = o.data.copy()
    if o.type == 'CURVE' and kinds[o.name] == 'hair': o.data.bevel_resolution = 0; o.data.resolution_u = min(3, o.data.resolution_u)
    elif o.type == 'CURVE': o.data.bevel_resolution = min(3, o.data.bevel_resolution); o.data.resolution_u = min(12, o.data.resolution_u)
select(geo); bpy.ops.object.convert(target='MESH'); geo = list(bpy.context.selected_objects); KEEP = {'Fleece': .34, 'Nose': .6}
for o in geo:
    if kinds[o.name] != 'nap': continue
    k = KEEP.get(base(o.name), .55); bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table(); seen = set(); dead = []; r = random.Random(7)
    for v in bm.verts:                                                      # whole fibres go, never half of one
        if v in seen: continue
        st, isl = [v], []; seen.add(v)
        while st:
            x = st.pop(); isl.append(x)
            for e in x.link_edges:
                y = e.other_vert(x)
                if y not in seen: seen.add(y); st.append(y)
        if r.random() > k: dead += isl
    bmesh.ops.delete(bm, geom=dead, context='VERTS'); bm.to_mesh(o.data); bm.free()
final, g = list(mouth), {}
for o in geo:
    p = to[o.name]; mw = o.matrix_world.copy(); o.data.transform(p.matrix_world.inverted() @ mw)
    if mw.determinant() < 0: o.data.flip_normals()
    o.parent = p; o.matrix_parent_inverse = Matrix(); o.matrix_basis = Matrix()
    if kinds[o.name] in ('nap', 'hair'): o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons))
    g.setdefault((p.name, mats[o.name], kinds[o.name]), []).append(o)
for (p, m, kind), obs in g.items():
    for o in obs:
        for u in list(o.data.uv_layers): o.data.uv_layers.remove(u)
    select(obs)
    if len(obs) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = o.data.name = f"{kind}~{m.replace(' ', '_').replace('.', '_')}~{p[2:]}"; final.append(o)
select([root, *J.values(), *final]); name = 'lounge_body' if lounge else 'host'
bpy.ops.export_scene.gltf(filepath=os.path.join(out, name + '_raw.glb'), export_format='GLB', use_selection=True, export_animations=False, export_yup=True, export_texcoords=False, export_materials='EXPORT', export_image_format='NONE', export_morph=True, export_morph_normal=True, export_apply=False)
if not lounge: json.dump(INFO, open(os.path.join(out, 'host.json'), 'w')); print(json.dumps(INFO))
print('parts', len(final), 'faces', sum(len(o.data.polygons) for o in final), flush=True)
for o in sorted(final, key=lambda o: -len(o.data.polygons))[:14]: print('  ', o.name, len(o.data.polygons), 'mat', [round(x, 3) for x in next(n for n in o.data.materials[0].node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value[:3]])
