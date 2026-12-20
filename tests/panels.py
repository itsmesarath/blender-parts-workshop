"""Blender background tests for panel rims, topology evidence and generated materials."""
import json
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/blender-parts/scripts'))
import panel
import pbr
import workshop as w

out = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
out.mkdir(parents=True, exist_ok=False)
bpy.ops.wm.read_factory_settings(use_empty=True)
mesh = bpy.data.meshes.new('Half panel')
mesh.from_pydata([(-1, 0, 0), (1, 0, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
mesh.uv_layers.new(name='Surface')
for name in ['Paint', 'Lip', 'Unused']:
    material = bpy.data.materials.new(name)
    if not material.node_tree:
        material.use_nodes = True
    mesh.materials.append(material)
obj = bpy.data.objects.new('Panel', mesh)
bpy.context.scene.collection.objects.link(obj)
mirror = obj.modifiers.new('Across car', 'MIRROR')
mirror.use_axis = (False, True, False)
wall = obj.modifiers.new('Return', 'SOLIDIFY')
wall.thickness = .004
wall.material_offset_rim = 1
wall.use_rim_only = True
bpy.context.view_layer.update()
source = out/'Panel.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(source), copy=True)
original = w.digest(source)
try:
    w.main(['split', str(source), '--topology', '--out', str(out/'wrong')])
except ValueError as exc:
    assert '--topology requires inspect' in str(exc)
else:
    raise AssertionError('Topology flag accepted for split')
assert not (out/'wrong').exists()
w.main(['split', str(source), '--by', 'objects', '--keep-cages', '--out', str(out/'split'), '--glb'])
assert w.digest(source) == original
saved = out/'split/Workshop.blend'
before = w.digest(saved)
w.main(['inspect', str(saved), '--topology', '--out', str(out/'audit')])
assert w.digest(saved) == before
row, = json.loads((out/'audit/Review.json').read_text(encoding='utf8'))['objects']
assert row['usedMaterials'] == ['Lip', 'Paint']
assert row['topology']['boundaryEdges'] == 4 and row['topology']['quadFaces'] == 1
rim = row['viewport']['topology']
assert rim['quadFaces'] == 8 and rim['boundaryEdges'] == 6 and rim['multiFaceEdges'] == 0
assert row['viewport']['triangles'] == 16 and rim['triangleFaces'] == 0
assembly, parts = w.find_assembly()
piece, = parts
assert piece.modifiers['Return'].use_rim_only
assert abs(piece.modifiers['Return'].thickness-.004) < 1e-7
piece.modifiers['Return'].use_rim_only = False
bpy.context.view_layer.update()
assert w.validate(assembly, parts)['triangles'] == 20
closed = w.topology(w.evaluate(piece).data)
assert closed['quadFaces'] == 10 and closed['interiorPoles'] == 8
assert closed['boundaryEdges'] == closed['windingConflicts'] == closed['multiFaceEdges'] == 0
assert bpy.data.objects['Panel'].modifiers['Return'].use_rim_only
lip = piece.data.materials[1]
image = bpy.data.images.new('Swatch', 2, 2)
image.filepath_raw = str(out/'Swatch.png')
image.file_format = 'PNG'
image.save()
try:
    pbr.apply(parts, [dict(part='Panel', material='Lip', maps={'color':'Swatch.png'})], out)
except ValueError as exc:
    assert 'collapsed triangles' in str(exc), exc
else:
    raise AssertionError('Accepted the collapsed UVs generated on the lip')
assert piece.data.materials[1] == lip
pbr.apply(parts, [dict(part='Panel', material='Lip', preset='rubber')], out)
assert piece.data.materials[1] != lip and bpy.data.objects['Panel'].data.materials[1] == lip
panel.register()
assert bpy.ops.workshop.finish(slot=1, label='Satin lip', preset='alloy') == {'FINISHED'}
alt, = w.find_assembly()[1]
assert alt.data.materials[1] != piece.data.materials[1]
assert alt.data.materials[2] == piece.data.materials[2]
panel.unregister()
w.source(out/'split/Assembled.glb')
assert sum(w.snap(o.data) for o in w.choose(None)) == 16
assert {m.name for o in w.choose(None) for m in o.data.materials if m} == {'Paint', 'Lip'}

# A three-face fan on edge 0-1, two faces traversing 1-2 the same way,
# an isolated pentagon, a wire edge and one loose vertex.
bad = bpy.data.meshes.new('Mixed')
bad.from_pydata([(i, i*i, 0) for i in range(14)], [(11, 12)],
                [(0, 1, 2), (1, 0, 3), (0, 1, 4), (1, 2, 5), (6, 7, 8, 9, 10)])
audit = w.topology(bad)
assert audit['triangleFaces'] == 4 and audit['ngonFaces'] == 1
assert audit['samples']['ngonFaces'] == [4] and audit['samples']['looseVertices'] == [13]
assert audit['multiFaceEdges'] == audit['wireEdges'] == audit['windingConflicts'] == 1
assert set(bad.edges[audit['samples']['multiFaceEdges'][0]].vertices) == {0, 1}
assert set(bad.edges[audit['samples']['windingConflicts'][0]].vertices) == {1, 2}
assert audit['boundaryEdges'] == 12 and audit['interiorPoles'] == 0
assert len(audit['samples']['boundaryEdges']) == 8
print('PASS panel thickness, generated materials, topology evidence and GLB round trip')
