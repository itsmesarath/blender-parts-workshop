"""Exercise a half-panel through the Parts sidebar, saved graph and static export."""
import json
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/blender-parts/scripts'))
import panel
import workshop as w

out = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
out.mkdir(parents=True, exist_ok=False)


def reject(call, message):
    try:
        call()
    except ValueError as exc:
        assert message in str(exc), exc
    else:
        raise AssertionError('Expected rejection for ' + message)


bpy.ops.wm.read_factory_settings(use_empty=True)
mesh = bpy.data.meshes.new('Half hood')
mesh.from_pydata([(x, y, 1 - .2*y*y) for x in (-1, 0, 1) for y in (0, .6, 1)],
                 [], [(i, i+3, i+4, i+1) for i in (0, 1, 3, 4)])
mesh.uv_layers.new(name='Surface')
mesh.materials.append(bpy.data.materials.new('Paint'))
weight = mesh.attributes.new('bevel_weight_edge', 'FLOAT', 'EDGE')
for edge in mesh.edges:
    if all(i % 3 == 1 for i in edge.vertices):
        weight.data[edge.index].value = .5
hood = bpy.data.objects.new('Hood', mesh)
bpy.context.scene.collection.objects.link(hood)
hood.location.x = 2
mirror = hood.modifiers.new('Across car', 'MIRROR')
mirror.use_axis = (False, True, False)
bevel = hood.modifiers.new('Shoulder', 'BEVEL')
bevel.limit_method = 'WEIGHT'
bevel.width = .05
sub = hood.modifiers.new('Skin', 'SUBSURF')
sub.levels = 1
sub.render_levels = 2
bpy.ops.mesh.primitive_cube_add(size=.1, location=(4, 0, 1))
trim = bpy.context.object
trim.name = 'Trim'
hood.select_set(True)
bpy.context.view_layer.update()
source = out/'Source.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(source), copy=True)
sha = w.digest(source)
expected = w.snap(w.evaluate(hood).data) + 12
assert expected > 2 * 4 * 4 * 2 + 12  # weighted bevel adds faces beyond Mirror + Subsurf
reject(lambda: w.workbench([hood], 'objects'), 'static mesh')
reject(lambda: w.workbench([hood], 'groups', keep_cages=True), 'objects')
mirror.mirror_object = trim
reject(lambda: w.workbench([hood], 'objects', keep_cages=True), 'Mirror')
mirror.mirror_object = None
bad = hood.modifiers.new('Unsupported', 'DISPLACE')
reject(lambda: w.workbench([trim, hood], 'objects', keep_cages=True), 'DISPLACE')
hood.modifiers.remove(bad)
mirror.use_bisect_axis = (False, True, False)
mirror.use_bisect_flip_axis = (False, True, False)
bpy.context.view_layer.update()
reject(lambda: w.workbench([trim, hood], 'objects', keep_cages=True), 'cage surface')
mirror.use_bisect_axis = (False, False, False)
mirror.use_bisect_flip_axis = (False, False, False)
bpy.context.view_layer.update()
assert len(bpy.context.scene.objects) == 2 and hood.visible_get() and trim.visible_get()

panel.register()
settings = bpy.context.window_manager.blender_parts
assert not settings.keep_cages
settings.keep_cages = True
assert bpy.ops.workshop.split() == {'FINISHED'}
assembly, parts = w.find_assembly()
assert w.validate(assembly, parts, unchanged=True)['triangles'] == expected
piece, = [p for p in parts if p[w.TAG] == 'Hood']
assert piece.data != mesh and len(piece.data.vertices) == 9
assert piece.data.attributes['bevel_weight_edge'] and piece.data.materials[0] == mesh.materials[0]
piece.modifiers['Skin'].levels = 2
bpy.context.view_layer.update()
assert sub.levels == 1 and w.validate(assembly, parts)['triangles'] > expected
panel.unregister()

w.main(['split', str(source), '--keep-cages', '--by', 'objects', '--out', str(out/'split'), '--glb'])
assert w.digest(source) == sha
report = json.loads((out/'split/Review.json').read_text(encoding='utf8'))
assert report['triangles'] == report['originalTriangles'] == expected
assert all(abs(row[1]-y) < 1e-5 for row, y in zip(report['bounds'], (-1, 1)))
w.main(['inspect', str(out/'split/Workshop.blend'), '--out', str(out/'inspect')])
rows = json.loads((out/'inspect/Review.json').read_text(encoding='utf8'))['objects']
row, = [r for r in rows if r['part'] == 'Hood']
assert row['triangles'] == 8 and row['viewport']['triangles'] == expected-12
w.source(out/'split/Workshop.blend')
assembly, parts = w.find_assembly()
piece, = [p for p in parts if p[w.TAG] == 'Hood']
assert [m.type for m in piece.modifiers] == ['MIRROR', 'BEVEL', 'SUBSURF']
assert piece.modifiers[1].limit_method == 'WEIGHT' and piece.modifiers[2].render_levels == 2
assert bpy.data.objects['Hood'].hide_render and bpy.data.objects['Hood'].data != piece.data
reject(lambda: w.save_graph(assembly, parts, None, budget=expected-1), 'budget')
w.refine(parts, {'Hood': {'scale': [1, 1.1, 1]}})
scaled = w.validate(assembly, parts)['bounds']
assert all(abs(row[1]-y) < 1e-5 for row, y in zip(scaled, (-1.1, 1.1)))
w.source(out/'split/Assembled.glb')
meshes = w.choose(None)
assert sum(w.snap(o.data) for o in meshes) == expected
assert any(o.data.uv_layers and any(m and m.name == 'Paint' for m in o.data.materials) for o in meshes)
print('PASS editable cage, sidebar, rejection paths, saved stack and GLB round trip', expected)
