"""Blender 5.3 smoke and regression tests. Run in factory background mode."""
import json
from pathlib import Path
import struct
import sys

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / 'skills/blender-parts/scripts'
sys.path.insert(0, str(SCRIPTS))
import workshop as w
import panel
import pbr
import surface


OUT = Path(sys.argv[sys.argv.index('--')+1]).resolve()
OUT.mkdir(exist_ok=False, parents=True)
CHECKS = []


def expect(cond, what):
    if not cond:
        raise AssertionError(what)
    CHECKS.append(what)


def rejects(case, text):
    try:
        case()
    except (ValueError, KeyError, RuntimeError, FileNotFoundError) as exc:
        expect(text.lower() in str(exc).lower(), f"expected {text}, got {exc}")
    else:
        raise AssertionError('Expected rejection for '+text)


def texture(name, rgb):
    im = bpy.data.images.new(name, 16, 8, alpha=False)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels[:] = [v / 255 for v in (*rgb, 255)] * 128
    im.filepath_raw = str(OUT / name)
    im.file_format = 'PNG'
    im.save()
    bpy.data.images.remove(im)


def start():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = bpy.data.meshes.new('Two slots')
    mesh.from_pydata([(x, y, 0) for i in [0, 3] for x, y in (
        (i, 0), (i+2, 0), (i+2, 1), (i, 1))], [], [(0, 1, 2, 3), (4, 5, 6, 7)])
    for name in ['Enamel', 'Trim', 'Unused']:
        mat = bpy.data.materials.new(name)
        if not mat.node_tree:
            mat.use_nodes = True
        mesh.materials.append(mat)
    mesh.polygons[1].material_index = 1
    # Deliberately different UV bases. Trim is collapsed on Surface, never on a painted face.
    for name, coords in [('Lookup', [(0, 0), (0, 1), (1, 1), (1, 0)]*2),
                         ('Surface', [(0, 0), (1, 0), (1, 1), (0, 1)]+[(.5, .5)]*4)]:
        layer = mesh.uv_layers.new(name=name)
        for corner, pair in zip(layer.data, coords):
            corner.uv = pair
    mesh.uv_layers['Surface'].active_render = True
    mesh.uv_layers.active_index = 0
    mesh.update()
    objs = []
    for i, name in enumerate(('Left', 'Right')):
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location.y = 2*i
        objs.append(obj)
    bpy.context.view_layer.update()
    texture('paint.png', (41, 118, 177))
    texture('normal.png', (180, 128, 244))
    texture('packed.png', (37, 127, 219))
    return w.workbench(objs, 'objects', adjust_ui=False)


def glb_data(file):
    raw = file.read_bytes()
    size = int.from_bytes(raw[12:16], 'little')
    return json.loads(raw[20:20+size]), raw[28+size:]


def verify_delivery(file, expected):
    doc, binary = glb_data(file)
    mat, = [v for v in doc['materials'] if v['name'] == expected]
    channels = mat['pbrMetallicRoughness']
    normal = mat['normalTexture']
    ao = mat['occlusionTexture']
    mr = channels['metallicRoughnessTexture']
    tex = channels['baseColorTexture']
    expect(abs(normal.get('scale', 1)-.37) < .0001, 'normal strength exported')
    expect(np.allclose(channels['baseColorFactor'][:3], surface.linear('#C0F2EF')), 'linear tint exported')
    expect(all(x.get('texCoord', 0) == 1 for x in (ao, mr, normal, tex)), 'named UV survives export')
    expect(doc['textures'][ao['index']]['source'] == doc['textures'][mr['index']]['source'], 'single ORM image')
    ref = doc['images'][doc['textures'][ao['index']]['source']]
    view = doc['bufferViews'][ref['bufferView']]
    start = view.get('byteOffset', 0)
    encoded = binary[start:start+view['byteLength']]
    saved = OUT / 'roundtrip.png'
    saved.write_bytes(encoded)
    im = bpy.data.images.load(str(saved), check_existing=False)
    im.colorspace_settings.name = 'Non-Color'
    channels = np.rint(np.array(im.pixels[:3])*255).astype(int).tolist()
    expect(channels == [37, 127, 219], f"ORM channel witness: {channels}")
    prim, = [p for m in doc['meshes'] for p in m['primitives']
             if doc['materials'][p['material']]['name'] == expected]
    acc = doc['accessors'][prim['attributes']['TANGENT']]
    view = doc['bufferViews'][acc['bufferView']]
    tangent = struct.unpack_from('<4f', binary, view.get('byteOffset', 0)+acc.get('byteOffset', 0))
    expect(np.allclose(tangent[:3], [1, 0, 0], atol=1e-5), f"correct tangent axis: {tangent}")


def exercise():
    a, (left, right) = start()
    parts = [left, right]
    expect(np.allclose(surface.linear('#808080'), [.2158605]*3), 'sRGB midpoint')
    expect(all(surface.srgb(surface.linear(f"#{i:02x}00ff")) == f"#{i:02X}00FF"
               for i in range(256)), 'all sRGB code points round-trip')
    rejects(lambda: surface.linear('#123'), '#RRGGBB')
    expect(surface.default_uv(left.data) == 'Surface', 'render UV after split')
    stats = surface.UVSample(left, 'Surface', 0).metrics(16, 8)
    expect(stats['pxPerMetreP10P50P90'] == [8, 8, 8] and stats['stretchP95'] == 1, 'non-square texture density')
    expect(surface.UVSample(left, 'Surface', 1).info['collapsed'] == 2, 'collapsed adjacent slot identified')
    base = dict(part='Left', material='Enamel')
    original = left.material_slots[0].material
    apply = lambda *rows: pbr.apply(parts, list(rows), OUT)
    for extra, error in [
            ({'material': 'Unused', 'coat': .5}, 'one used material'),
            ({'material': 'Trim', 'maps': {'roughness': 'packed.png'}, 'uv': 'Surface'}, 'collapsed'),
            ({'uv': 'No such set', 'maps': {'color': 'paint.png'}}, 'missing UV'),
            ({'maps': {'orm': 'packed.png', 'metallic': 'packed.png'}}, 'just one packed'),
            ({'metallic': .3, 'maps': {'orm': 'packed.png'}}, 'constant or an image'),
            ({'coat': True}, 'must be a number'),
            ({'roughness': -1}, 'must be a number'),
            ({'strength': .1}, 'direct tangent'),
            ({'preset': 'magic'}, 'Unknown preset'),
            ({'replace': 1}, 'must be true'),
            ({'metalic': .1}, 'Unknown settings'),
            ({'color': '#E73', 'preset': 'lacquer'}, '#RRGGBB')]:
        rejects(lambda: apply(base | extra), error)
    rejects(lambda: apply(base | {'preset': 'lacquer'}, base | {'preset': 'rubber'}), 'duplicate material')
    rejects(lambda: json.loads('{"uv":"a","uv":"b"}', object_pairs_hook=pbr._unique), 'duplicate JSON')
    expect(left.material_slots[0].material == original, 'failed batch preserves assignments')
    first = base | dict(maps={'color': 'paint.png', 'orm': 'packed.png', 'normal': 'normal.png'},
                        strength=.37, uv='Surface', tint='#C0F2EF', preset='lacquer')
    apply(first)
    changed = left.material_slots[0].material
    expect(changed != original and right.material_slots[0].material == original, 'shared original protected')
    expect(left.material_slots[1].material == right.material_slots[1].material, 'other slot protected')
    linked = [n for n in changed.node_tree.nodes if n.type == 'TEX_IMAGE']
    expect(len(linked) == 3 and all(n.image.packed_file for n in linked), 'images packed')
    expect(all(n.image.colorspace_settings.name == ('sRGB' if n.label == 'color' else 'Non-Color')
               for n in linked), 'data and color decoded separately')
    rejects(lambda: apply(first), 'already linked')
    rejects(lambda: apply(base | {'roughness': .5}), 'already linked')
    rejects(lambda: apply(base | {'tint': '#003344'}), 'avoid stacking')
    expect(len(surface.audit([left], 1)) == 2, 'only used slots audited')
    name = changed.name
    report = w.save_graph(a, parts, OUT/'Linked.blend', OUT/'Linked.glb')
    record, = [v for v in report['export']['primitives'] if v['material'] == name]
    expect(record['maps']['normal']['uv'] == 1, 'export record uses requested normal UV')
    expect(record['maps']['occlusion']['image'] == record['maps']['metallicRoughness']['image'],
           'export record tracks packed ORM')
    expect(left.data.uv_layers.active_index == 0, 'disposable export does not change authoring UV')
    rejects(lambda: w.export_glb(a, OUT/'Linked.glb'), 'unused GLB')
    n = surface.shader_for(changed).inputs['Normal'].links[0].from_node
    n.uv_map = 'Lookup'
    rejects(lambda: w.export_glb(a, OUT/'Wrong.glb'), 'normal texture and tangent UVs differ')
    expect(not (OUT/'Wrong.glb').exists(), 'invalid basis stopped before export')
    n.uv_map = 'Surface'
    verify_delivery(OUT/'Linked.glb', name)
    w.source(OUT/'Linked.blend')
    a, (left, right) = w.find_assembly()
    panel.register()
    opt = panel.ready(bpy.context)
    opt.index = 0
    original = left.material_slots[0].material
    expect(bpy.ops.workshop.finish(slot=0, label='Quiet', preset='enamel', relief=True,
                                   strength=.09) == {'FINISHED'}, 'panel finish creates a design')
    a, (alternate, other) = w.find_assembly()
    expect(other == right and left != alternate, 'only selected design switched')
    shader = surface.shader_for(alternate.material_slots[0].material)
    expect(all(shader.inputs[k].is_linked for k in ('Normal', 'Base Color', 'Roughness', 'Metallic')),
           'links survive a new preset')
    def strength(obj):
        node = surface.shader_for(obj.material_slots[0].material)
        return node.inputs['Normal'].links[0].from_node.inputs['Strength'].default_value
    expect(abs(strength(alternate)-.09) < .001 and abs(strength(left)-.37) < .001,
           'inactive variant retains relief')
    config = OUT/'batch.json'
    config.write_text(json.dumps([base | dict(strength=.21)]), encoding='utf8')
    w.save_graph(a, [alternate, other], OUT/'Alternate.blend')
    expect(bpy.ops.workshop.switch(target=left.name) == {'FINISHED'}, 'UI can revert to original')
    expect(w.find_assembly()[1][0].material_slots[0].material == original, 'original restored')
    panel.unregister()
    pbr.run(OUT/'Alternate.blend', config, OUT/'Again.blend')
    rejects(lambda: pbr.run(OUT/'Alternate.blend', config, OUT/'Again.blend'), 'new .blend')
    w.source(OUT/'Again.blend')
    a, parts = w.find_assembly()
    hidden, = [o for o in bpy.context.scene.objects if o.get(w.TAG) == 'Left' and o != parts[0]]
    expect(abs(strength(parts[0])-.21) < .001 and abs(strength(hidden)-.37) < .001,
           'recipe resolves linked variant after reopening')
    pbr.apply(parts, [dict(part='Right', material='Enamel', maps={'color': 'paint.png',
              'mr':'paint.png', 'normal':'normal.png'}, uv='Surface')], OUT)
    target = parts[1].material_slots[0].material
    slots = [n for n in target.node_tree.nodes if n.type == 'TEX_IMAGE']
    expect(len({n.image for n in slots}) == 3, 'one source used as both data and color has independent decoding')
    w.export_glb(a, OUT/'Separate.glb')
    doc, _ = glb_data(OUT/'Separate.glb')
    entry, = [m for m in doc['materials'] if m['name'] == target.name]
    expect('occlusionTexture' not in entry, 'MR map does not invent occlusion')
    expect('metallicRoughnessTexture' in entry['pbrMetallicRoughness'], 'MR exported')
    # Conflicting UV bases cannot share Blender 5.3's one calculated tangent layer.
    normal = surface.shader_for(target).inputs['Normal'].links[0].from_node
    normal.uv_map = 'Lookup'
    normal.inputs['Color'].links[0].from_node.inputs['Vector'].links[0].from_node.uv_map = 'Lookup'
    rejects(lambda: w.export_glb(a, OUT/'Mixed.glb'), 'multiple tangent UV layers')
    expect(not (OUT/'Mixed.glb').exists(), 'mixed tangent sets stopped before export')
    pbr.apply(parts, [dict(part=['Left', 'Right'], material='Trim', color='#3F5962',
                            preset='polymer')], OUT)
    for obj in parts:
        pin = surface.shader_for(obj.material_slots[1].material).inputs['Base Color']
        expect(surface.srgb(pin.default_value) == '#3F5962', 'solid color works on a palette UV slot')
    linked_color = surface.shader_for(parts[1].material_slots[1].material)
    linked_color.inputs['Transmission Weight'].default_value = .82
    rejects(lambda: pbr.connect(parts[1].material_slots[1].material, {}, preset='glazing'), 'opaque shells')
    (OUT/'checks.json').write_text(json.dumps(CHECKS, indent=2), encoding='utf8')
    print('PASS', len(CHECKS), 'checks')


if __name__ == '__main__':
    exercise()
