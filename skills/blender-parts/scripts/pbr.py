"""Non-destructive, per-slot surface recipes for Blender Parts Workshop."""
import importlib.util
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def sibling(name):
    spec = importlib.util.spec_from_file_location('blender_parts_' + name,
                                                 Path(__file__).with_name(name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


surface = sibling('surface')
# Each preset sets only unlinked parameters. Colors and textures remain the artist's.
#                              metal   rough   coat   coat roughness
PRESETS = {
    'lacquer':  ('Paint • lacquer', 0., .30, .65, .15),
    'enamel':   ('Paint • satin',   0., .42, .20, .29),
    'glazing':  ('Glass • opaque proxy', 0., .085, .34, .075),
    'alloy':    ('Metal • satin',   1., .30, 0., .25),
    'polymer':  ('Polymer • trim',  0., .44, .06, .36),
    'rubber':   ('Rubber • dry',    0., .69, 0., .40),
    'timber':   ('Timber • sealed', 0., .48, .19, .35),
    'masonry':  ('Masonry • dry',   0., .78, 0., .40),
}
SOCKETS = {'metallic': 'Metallic', 'roughness': 'Roughness', 'coat': 'Coat Weight',
           'coat_roughness': 'Coat Roughness', 'color': 'Base Color', 'normal': 'Normal'}
INPUTS = {k: SOCKETS[k] for k in ('color', 'roughness', 'metallic', 'normal')}
PACKED = {'orm', 'mr'}
PARAMS = {'color', 'metallic', 'roughness', 'coat', 'coat_roughness'}
OPTIONS = PARAMS | {'strength', 'preset', 'replace', 'uv', 'tint'}
ORIGIN = 'WorkshopSourceMaterial'


def _amount(key, value):
    if type(value) not in (float, int) or not 0 <= value <= 1:
        raise ValueError(f"{key} must be a number in [0, 1]")
    return value


def _occlusion(tree):
    groups = [n for n in tree.nodes if n.type == 'GROUP' and n.node_tree and
              n.node_tree.name in ('glTF Material Output', 'glTF Settings')]
    if len(groups) > 1:
        raise ValueError("Ambiguous occlusion groups")
    if groups:
        return groups[0]
    group = bpy.data.node_groups.get('glTF Material Output')
    if not group:
        group = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
        group.interface.new_socket(name='Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
        group.nodes.new('NodeGroupInput')
        group.nodes.new('NodeGroupOutput')
    target = tree.nodes.new('ShaderNodeGroup')
    target.node_tree = group
    target.location = (300, -650)
    return target


def _plan(material, maps, opts):
    shader = surface.shader_for(material)
    if not isinstance(maps, dict) or set(maps) - INPUTS.keys() - PACKED:
        raise ValueError("Expected color, roughness, metallic, normal, mr or orm maps")
    unknown = set(opts) - OPTIONS
    if unknown:
        raise ValueError(f"Unknown settings: {sorted(unknown)}")
    if type(opts.get('replace', False)) is not bool:
        raise ValueError("replace must be true or false")
    if 'uv' in opts and (not maps or not isinstance(opts['uv'], str) or not opts['uv']):
        raise ValueError("uv requires a named layer and an image map")
    roles = set(maps)
    if roles & PACKED:
        if len(roles & (PACKED | {'metallic', 'roughness'})) != 1:
            raise ValueError("Supply just one packed map or separate roughness and metallic")
        roles.update(('metallic', 'roughness'))
    if roles & opts.keys() & PARAMS:
        raise ValueError("Choose a constant or an image for a channel")
    for key in roles & INPUTS.keys():
        if shader.inputs[INPUTS[key]].is_linked and not opts.get('replace'):
            raise ValueError(f"{key} already linked. Confirm replace on a copy.")
    settings = {}
    if 'preset' in opts:
        preset = opts['preset']
        if not isinstance(preset, str) or preset not in PRESETS:
            raise ValueError(f"Unknown preset. Choose from {', '.join(PRESETS)}")
        if preset == 'glazing':
            for key, expected in [('Transmission Weight', 0), ('Alpha', 1)]:
                pin = shader.inputs[key]
                if pin.is_linked or abs(pin.default_value - expected) > 1e-5:
                    raise ValueError("Glazing is for opaque shells only. Preserve real glass separately.")
        keys = ('metallic', 'roughness', 'coat', 'coat_roughness')
        for k, v in zip(keys, PRESETS[preset][1:]):
            if k not in roles and not shader.inputs[SOCKETS[k]].is_linked:
                settings[k] = v
    for key in PARAMS & opts.keys():
        pin = shader.inputs[SOCKETS[key]]
        if pin.is_linked:
            raise ValueError(f"{key} already linked. A constant would discard that link.")
        v = opts[key]
        settings[key] = (*surface.linear(v), pin.default_value[3]) if key == 'color' else _amount(key, v)
    normal = None
    if 'strength' in opts:
        _amount('strength', opts['strength'])
        if 'normal' not in maps:
            links = shader.inputs['Normal'].links
            normal = links[0].from_node if links else None
            if (not normal or normal.type != 'NORMAL_MAP' or normal.space != 'TANGENT'
                    or normal.inputs['Strength'].is_linked or normal.mute):
                raise ValueError("strength needs a new normal image or a direct tangent Normal Map")
    if 'tint' in opts:
        surface.linear(opts['tint'])
        links = shader.inputs['Base Color'].links
        if 'color' not in maps and (not links or links[0].from_node.type != 'TEX_IMAGE'
                                    or links[0].from_socket.name != 'Color'):
            raise ValueError("Tint requires a direct Base Color image. Avoid stacking tints.")
    if not (maps or settings or normal or 'tint' in opts):
        raise ValueError("Nothing to apply. Check existing links and recipe settings.")
    return shader, settings, normal


def connect(material, maps, *, coat=None, strength=None, replace=False, **options):
    """Edit a private material. Map values are loaded Blender images, never filenames."""
    opts = dict(options, replace=replace)
    if strength is not None:
        opts['strength'] = strength
    if coat is not None:
        opts['coat'] = coat
    shader, settings, normal = _plan(material, maps, opts)
    tree = material.node_tree
    link = tree.links.new
    for key, image in maps.items():
        space = 'sRGB' if key == 'color' else 'Non-Color'
        if not image or image.colorspace_settings.name != space or min(image.size) < 1:
            raise ValueError(f"{key} requires a loaded {space} texture")
    if 'orm' in maps:
        occlusion = _occlusion(tree).inputs.get('Occlusion')
        if not occlusion or (occlusion.is_linked and not replace):
            raise ValueError("Missing or occupied glTF Occlusion socket")
    for key, value in settings.items():
        shader.inputs[SOCKETS[key]].default_value = value
        if key == 'color':
            material.diffuse_color = value
        if key in ('roughness', 'metallic'):
            setattr(material, key, value)
    if normal:
        normal.inputs['Strength'].default_value = strength
    uv = opts.get('uv')
    # Keep replaced branches readable. A repeated edit should not stack image nodes.
    left = min([n.location.x for n in tree.nodes if n.type == 'TEX_IMAGE'] or [shader.location.x - 540])
    origin = min(left - 395, shader.location.x - 935)
    if uv:
        source = tree.nodes.new('ShaderNodeUVMap')
        source.uv_map = uv
        source.location = Vector((origin - 325, shader.location.y + 280))
    for role, image in maps.items():
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.label = role
        index = 1 if role in PACKED else list(INPUTS).index(role)
        tex.location = Vector((origin, shader.location.y + 305 - 355 * index))
        if uv:
            link(source.outputs['UV'], tex.inputs['Vector'])
        output = tex.outputs["Color"]
        if role in PACKED:
            split = tree.nodes.new('ShaderNodeSeparateColor')
            split.mode = 'RGB'
            split.location = tex.location + Vector((365, 0))
            link(output, split.inputs[0])
            if role == 'orm':
                link(split.outputs[0], occlusion)
            link(split.outputs[1], shader.inputs['Roughness'])
            link(split.outputs[2], shader.inputs['Metallic'])
            continue
        if role == 'normal':
            normal = tree.nodes.new('ShaderNodeNormalMap')
            normal.space = 'TANGENT'
            normal.uv_map = uv or ''
            normal.location = tex.location + Vector((400, 0))
            normal.inputs['Strength'].default_value = 1. if strength is None else strength
            link(output, normal.inputs['Color'])
            output = normal.outputs['Normal']
        link(output, shader.inputs[INPUTS[role]])
        if role == 'color':
            tree.nodes.active = tex
    if 'tint' in options:
        socket = shader.inputs['Base Color']
        src = socket.links[0].from_socket
        mix = tree.nodes.new('ShaderNodeMix')
        mix.data_type = 'RGBA'
        mix.blend_type = 'MULTIPLY'
        mix.label = 'Pigment tint'
        mix.location = shader.location + Vector((-350, 290))
        mix.inputs[0].default_value = 1.
        mix.inputs[7].default_value = (*surface.linear(options['tint']), 1.)
        link(src, mix.inputs[6])
        link(mix.outputs[2], socket)


def copy_material(mat):
    clone = mat.copy()
    clone[ORIGIN] = mat.get(ORIGIN, mat.name)
    return clone


def viewport_object(obj):
    """Include faces generated by modifiers, such as a separate Solidify rim."""
    return obj.evaluated_get(bpy.context.evaluated_depsgraph_get()) if obj.modifiers else obj


def used_slots(obj):
    return {p.material_index for p in viewport_object(obj).data.polygons}


def slot_for(obj, name):
    """Match only used slots on the linked design. Do not guess from .001 suffixes."""
    used = used_slots(obj)
    slots = [(i, s.material) for i, s in enumerate(obj.material_slots) if i in used and s.material]
    exact = [(i, m) for i, m in slots if m.name == name]
    matches = exact or [(i, m) for i, m in slots if m.get(ORIGIN) == name]
    if len(matches) != 1:
        raise ValueError(f"{obj.name}: expected one used material {name!r}, found {len(matches)}")
    return matches[0]


def _load(file, role, cache):
    if not file.is_file():
        raise ValueError(f"Expected an image file: {file}")
    if role == 'color' and file.suffix.lower() in {'.exr', '.hdr'}:
        raise ValueError("Use sRGB color artwork. Convert linear or HDR color explicitly.")
    space = 'sRGB' if role == 'color' else 'Non-Color'
    key = (file, space)
    if key not in cache:
        im = bpy.data.images.load(str(file), check_existing=False)
        if im.source != 'FILE' or min(im.size) < 1:
            raise ValueError(f"Expected a readable still image: {file}")
        im.colorspace_settings.name = space
        im.pack()
        cache[key] = im
    return cache[key]


def apply(parts, recipes, folder):
    """Prepare a whole batch before committing any slot assignments."""
    if not isinstance(recipes, list) or not recipes:
        raise ValueError("Provide a non-empty list of surface recipes")
    by_name = {obj['WorkshopPart']: obj for obj in parts}
    if len(by_name) != len(parts):
        raise ValueError('Pass only the linked designs returned by find_assembly')
    plan, seen = [], set()
    for rec in recipes:
        if not isinstance(rec, dict) or not {'part', 'material'} <= rec.keys():
            raise ValueError("Each recipe requires part and material")
        names = rec['part'] if isinstance(rec['part'], list) else [rec['part']]
        if not names or not all(isinstance(s, str) and s in by_name for s in names):
            raise ValueError(f"Unknown or empty part selection {names}")
        if not isinstance(rec['material'], str) or not rec['material']:
            raise ValueError("Specify a material by name")
        opts = {k: v for k, v in rec.items() if k not in ('part', 'material', 'maps')}
        files = rec.get('maps', {})
        if not isinstance(files, dict) or any(not isinstance(s, str) or not s for s in files.values()):
            raise ValueError("maps requires role and filename pairs")
        paths = {k: (folder / v).resolve(strict=True) for k, v in files.items()}
        for name in names:
            obj = by_name[name]
            idx, material = slot_for(obj, rec['material'])
            if obj.material_slots[idx].link != 'DATA' or obj.library or obj.data.library:
                raise ValueError(f"{obj.name}: make a local mesh with data-linked slots")
            if (obj, idx) in seen:
                raise ValueError(f"{name}: duplicate material recipe")
            seen.add((obj, idx))
            _plan(material, paths, opts)
            local = opts.copy()
            if files:
                uv = opts.get('uv', surface.default_uv(obj.data))
                if not uv:
                    raise ValueError(f"{name}: choose a render UV layer")
                stats = surface.UVSample(viewport_object(obj), uv, idx).info
                if stats['collapsed']:
                    raise ValueError(f"{name}: {stats['collapsed']} collapsed triangles in {uv}. "
                                     "Check for palette UVs or unwrap the surface on a copy.")
                local['uv'] = uv
            plan.append((obj, idx, material, paths, local, id(rec)))
    images, copies = {}, {}
    updates = []
    for obj, idx, mat, paths, opts, group in plan:
        key = (group, mat, opts.get('uv'))
        if key not in copies:
            loaded = {k: _load(p, k, images) for k, p in paths.items()}
            changed = copy_material(mat)
            changed.name = obj['WorkshopPart'] + ' | ' + mat.get(ORIGIN, mat.name)
            connect(changed, loaded, **opts)
            copies[key] = changed
        updates.append((obj, idx, copies[key]))
    for obj, idx, changed in updates:
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        obj.material_slots[idx].material = changed
        obj['WorkshopChecked'] = False
    bpy.context.view_layer.update()
    return len(updates)


def _unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def run(source, config, dest):
    if dest.exists() or dest.suffix.lower() != '.blend' or not dest.parent.is_dir():
        raise ValueError("Choose a new .blend output in an existing directory")
    w = sibling('workshop')
    recipes = json.loads(config.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique)
    w.source(source)
    body, parts = w.find_assembly()
    updated = apply(parts, recipes, config.parent)
    w.validate(body, parts)
    result = bpy.ops.wm.save_as_mainfile(filepath=str(dest), compress=True, copy=True)
    w.check('FINISHED' in result and dest.is_file(), "Cannot save the finished assembly")
    print(f"Finished {updated} slots. Saved {dest}")


if __name__ == '__main__':
    run(*(Path(s).resolve() for s in sys.argv[sys.argv.index('--') + 1:]))
