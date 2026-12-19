"""Reproducible, source-safe finish reviews in Blender 5.3. See references/finishes.md."""
import argparse
import importlib.util
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('blender_parts_pbr', HERE / 'pbr.py')
pbr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pbr)
w = pbr.sibling('workshop')
surface = pbr.surface
ANGLES = ('studio', 'strip', 'clay', 'distance', 'detail', 'zebra')


def points(obj):
    m = obj.matrix_world
    xyz = surface._array(obj.data.vertices, 'co', 3)
    return xyz @ np.asarray(m.to_3x3()).T + np.asarray(m.translation)


def frame(xyz, view, fraction=.88, ratio=16/9):
    """Fit actual vertices to a fixed lens. Reuse this exact transform for the other versions."""
    eye = Vector(view).normalized()
    if eye.length == 0:
        raise ValueError("Provide a nonzero view vector")
    rotate = (-eye).to_track_quat('-Z', 'Y')
    rotation = np.asarray(rotate.to_matrix())
    local = xyz @ rotation
    middle = (np.min(local, axis=0) + np.max(local, axis=0))/2
    cloud = local - middle
    lens = 80.
    f = 2 * lens / 36.
    radius = max(np.ptp(local, axis=0))
    distance = 2*radius
    # Centre the perspective projection even for an asymmetric silhouette.
    for _ in range(4):
        distance = float(max((cloud[:, 2] + f/fraction *
                             np.maximum(np.abs(cloud[:, 0]), ratio*np.abs(cloud[:, 1]))).max(),
                             cloud[:, 2].max() + .2*radius))
        slopes = cloud[:, :2] / (distance - cloud[:, 2:])
        offset = (np.min(slopes, axis=0) + np.max(slopes, axis=0))*distance/2
        cloud[:, :2] -= offset
        middle[:2] += offset
    return dict(location=(rotation @ (middle + (0., 0., distance))).tolist(),
                rotation=list(rotate), lens=lens)


def composition(geometry, detail, args):
    low, high = geometry.min(axis=0), geometry.max(axis=0)
    centre = (low+high)/2
    scale = float(max(high-low))
    if scale <= 0. or not np.isfinite(geometry).all():
        raise ValueError("Expected finite, non-empty geometry")
    shots = {}
    for angle in args.shots:
        cropped = angle in ('zebra', 'detail') and detail is not None
        xyz = detail if cropped else geometry
        eye = args.eye
        if angle == 'distance':
            eye = args.far_eye
        if cropped and args.detail_eye:
            eye = args.detail_eye
        shots[angle] = frame(xyz, eye, .82 if angle == 'distance' else .89)
    return dict(centre=centre.tolist(), size=scale, floor=float(low[2]),
                flat=bool(high[2]-low[2] < .02*scale), shots=shots)


def material(name, color, roughness):
    mat = bpy.data.materials.new(name)
    if not mat.node_tree:
        mat.use_nodes = True
    b = surface.shader_for(mat)
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = roughness
    return mat


def stage(subject, plan, args):
    """Make an isolated review scene. No imported light, camera, world, grade or compositor."""
    scene = bpy.data.scenes.new('Finish review')
    graph = bpy.context.evaluated_depsgraph_get()
    for part in subject:
        evaluated = part.evaluated_get(graph)
        mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=graph)
        obj = bpy.data.objects.new('Review | ' + part.name, mesh)
        obj.matrix_world = evaluated.matrix_world.copy()
        for i, slot in enumerate(evaluated.material_slots):
            if slot.link == 'OBJECT':
                mesh.materials[i] = slot.material
        scene.collection.objects.link(obj)
    bpy.context.window.scene = scene
    scene.world = bpy.data.worlds.new('Neutral surround')
    if not scene.world.node_tree:
        scene.world.use_nodes = True
    scene.world.node_tree.nodes.get('Background').inputs[0].default_value = (.27, .27, .27, 1)
    cam = bpy.data.cameras.new('Review camera')
    camera = bpy.data.objects.new('Review camera', cam)
    scene.collection.objects.link(camera)
    scene.camera = camera
    size = plan['size']
    cam.sensor_fit = 'HORIZONTAL'
    cam.sensor_width = 36.
    cam.clip_end = size * 200
    cam.clip_start = size * .0001
    mesh = bpy.data.meshes.new('Neutral floor')
    mesh.from_pydata([(u*size*80, v*size*80, 0) for u, v in
                      [(-1, -1), (1, -1), (1, 1), (-1, 1)]], [], [[0, 1, 2, 3]])
    mesh.materials.append(material('Satin graphite', (.035, .039, .048), .49))
    floor = bpy.data.objects.new('Floor', mesh)
    floor.location = (*plan['centre'][:2], plan['floor'] - size*.0002)
    floor['ReviewFloor'] = True
    scene.collection.objects.link(floor)
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = args.samples
    scene.cycles.seed = 7
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.use_adaptive_sampling = False
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.display_settings.display_device = 'sRGB'
    scene.view_settings.view_transform = args.transform
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = args.exposure
    scene.view_settings.gamma = 1.
    return scene


def lights(scene, plan, angle, eye):
    # All panels are white. Keep the rig fixed across finishes, including the detail view.
    size = plan['size']
    centre = Vector(plan['centre'])
    forward = Vector((*eye[:2], 0.)).normalized()
    if not forward.length:
        forward = Vector((0., -1., 0.))
    right = Vector((-forward.y, forward.x, 0.))
    for obj in list(scene.objects):
        if obj.type == 'LIGHT':
            bpy.data.objects.remove(obj, do_unlink=True)

    def panel(name, x, y, z, width, height, power, roll=0.):
        data = bpy.data.lights.new(name, 'AREA')
        data.shape = 'RECTANGLE'
        data.size = width*size
        data.size_y = height*size
        data.energy = power*size**2
        light = bpy.data.objects.new(name, data)
        scene.collection.objects.link(light)
        light.location = centre + (x*right + y*forward + Vector((0, 0, z)))*size
        light.rotation_euler = (centre-light.location).to_track_quat('-Z', 'Y').to_euler()
        light.rotation_euler.rotate_axis('Z', math.radians(roll))

    if angle == 'distance':
        panel('Broad sky', -.8, -.2, 1.4, 1.3, 1.4, 47)
        panel('Edge', .95, -.1, .47, .24, 1.8, 24)
        panel('Fill', 0., 1.1, .61, 1.2, .53, 26)
    elif angle == 'strip':
        panel('Grazing key', -.83, .20, .42, .065, 1.65, 17)
        panel('Long reflection', -.07, -.46, .74, 1.8, .075, 19, -12)
        panel('Right edge', 1.1, -.4, .45, .05, 1.4, 17)
        panel('Fill', 0., 1.2, 1.5, 1.4, 1.5, 23)
    else:
        panel('Soft key', -.58, .54, 1.08, .73, 1.12, 45, 28)
        panel('Roof strip', -.1, -.3, 1.1, 1.6, .28, 17, -14)
        panel('Back edge', 1.10, -.69, .54, 1.48, .24, 21, -19)
        panel('Fill', .89, .93, .38, .78, 1.08, 21, -25)
        panel('Left strip', -1., -.26, .33, .1, 1.03, 12)


def bands():
    """Unlit reflection bands expose kinks without using the asset's textures."""
    mat = material('Reflection check', (.18, .18, .18), .1)
    tree = mat.node_tree
    tree.nodes.clear()
    link = tree.links.new
    uv = tree.nodes.new('ShaderNodeTexCoord')
    axis = tree.nodes.new('ShaderNodeVectorMath')
    axis.operation = 'DOT_PRODUCT'
    axis.inputs[1].default_value = (.31, -.12, .94)
    link(uv.outputs['Reflection'], axis.inputs[0])
    rate = tree.nodes.new('ShaderNodeMath')
    rate.operation = 'MULTIPLY'
    rate.inputs[1].default_value = 40.
    link(axis.outputs['Value'], rate.inputs[0])
    wave = tree.nodes.new('ShaderNodeMath')
    wave.operation = 'SINE'
    link(rate.outputs[0], wave.inputs[0])
    ramp = tree.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = .11
    ramp.color_ramp.elements[0].color = (.037, .049, .065, 1.)
    ramp.color_ramp.elements[1].position = .28
    ramp.color_ramp.elements[1].color = (1., 1., 1., 1.)
    link(wave.outputs[0], ramp.inputs[0])
    emission = tree.nodes.new('ShaderNodeEmission')
    link(ramp.outputs[0], emission.inputs[0])
    out = tree.nodes.new('ShaderNodeOutputMaterial')
    link(emission.outputs[0], out.inputs[0])
    return mat


def render(scene, plan, args, label):
    clay = material('Clay', (.275, .275, .275), .37)
    overrides = {'zebra': bands(), 'clay': clay}
    floor = next(ob for ob in scene.objects if ob.get('ReviewFloor'))
    frames = {}
    for angle, shot in plan['shots'].items():
        camera = scene.camera
        camera.rotation_mode = 'QUATERNION'
        camera.rotation_quaternion = shot['rotation']
        camera.location = shot['location']
        camera.data.lens = shot['lens']
        scene.view_layers[0].material_override = overrides.get(angle)
        # A coplanar plate disappears against the same material on the floor.
        floor.hide_render = angle == 'zebra' or (angle == 'clay' and plan['flat'])
        scene.cycles.use_denoising = angle != 'zebra'
        lights(scene, plan, angle, args.eye)
        width = min(args.width, args.distance_width) if angle == 'distance' else args.width
        scene.render.resolution_x = width
        scene.render.resolution_y = round(width*9/16)
        dest = args.out / f"{label}-{angle}.png"
        scene.render.filepath = str(dest)
        result = bpy.ops.render.render(write_still=True, scene=scene.name)
        w.check('FINISHED' in result and dest.is_file(), f"Render failed for {angle}")
        frames[angle] = dict(file=dest.name, width=width, height=scene.render.resolution_y)
    return frames


def review(path, label, args, plan):
    digest = w.digest(path)
    w.source(path)
    scene = bpy.context.scene
    detail = None
    if any(o.get('WorkshopControl') for o in scene.objects):
        body, pieces = w.find_assembly()
        w.validate(body, pieces)
        subject = [body]
        if args.detail and plan is None:
            obj = next((p for p in pieces if p[w.TAG] == args.detail), None)
            w.check(obj, f"Unknown part for detail view: {args.detail}")
            detail = points(w.evaluate(obj))
    else:
        subject = pieces = w.choose(None)
        if args.detail and plan is None:
            obj = next((p for p in pieces if p.name == args.detail), None)
            w.check(obj, f"Unknown object for detail view: {args.detail}")
            detail = points(w.evaluate(obj))
    w.check(subject, 'No visible meshes to review')
    geometry = np.concatenate([points(w.evaluate(obj)) for obj in subject])
    scale = scene.unit_settings.scale_length
    if plan is None:
        plan = composition(geometry, detail, args)
    rows = surface.audit([w.evaluate(obj) for obj in pieces], scale)
    record = dict(label=label, name=path.name, sha256=digest, metresPerUnit=scale,
                  bounds=[geometry.min(axis=0).tolist(), geometry.max(axis=0).tolist()],
                  triangles=sum(w.snap(w.evaluate(obj).data) for obj in subject),
                  surfaces=rows, frames={})
    if not args.audit_only:
        record['frames'] = render(stage(subject, plan, args), plan, args, label)
    w.check(w.digest(path) == digest, f"Source changed during review: {path.name}")
    return plan, record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path, help='Current .blend or .glb')
    parser.add_argument('--before', type=Path, help='Earlier version in the same coordinates')
    parser.add_argument('--export', type=Path, help='Reimport an exported GLB at the same angles')
    parser.add_argument('--out', type=Path, required=True, help='New review directory')
    parser.add_argument('--detail', help='Exact part or object name on the current model')
    parser.add_argument('--shots', nargs='+', choices=ANGLES, default=['studio', 'strip', 'distance'])
    parser.add_argument('--eye', nargs=3, type=float, default=(-.82, -1., .34))
    parser.add_argument('--detail-eye', nargs=3, type=float)
    parser.add_argument('--far-eye', nargs=3, type=float, default=(.5, 0., 1.))
    parser.add_argument('--width', type=int, default=1280)
    parser.add_argument('--distance-width', type=int, default=360)
    parser.add_argument('--samples', type=int, default=24)
    parser.add_argument('--transform', default='Khronos PBR Neutral', choices=['Khronos PBR Neutral', 'AgX'])
    parser.add_argument('--exposure', type=float, default=-.65)
    parser.add_argument('--audit-only', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    if args.detail and 'detail' not in args.shots:
        args.shots.append('detail')
    if 'detail' in args.shots and not args.detail:
        parser.error('Provide --detail PART when requesting a detail view')
    if min(args.width, args.distance_width) < 64 or args.samples < 1:
        parser.error('Use at least 64 px and one sample')
    if args.export and args.export.suffix.lower() != '.glb':
        parser.error('Expected an exported GLB')
    args.out = args.out.resolve()
    args.out.mkdir(exist_ok=False, parents=True)
    data = dict(blender=bpy.app.version_string, transform=args.transform, exposure=args.exposure,
                samples=args.samples, detail=args.detail, versions=[])
    plan = None
    for label, path in [('current', args.model), ('before', args.before), ('export', args.export)]:
        if path:
            plan, record = review(path.resolve(strict=True), label, args, plan)
            data['versions'].append(record)
    data['plan'] = plan
    payload = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
    (args.out / 'Surfaces.json').write_text(payload + '\n', encoding='utf8')
    template = HERE.parent / 'assets' / 'proof.html'
    if template.is_file():
        html = template.read_text(encoding='utf8').replace('__SURFACES__', payload.replace('<', r'\u003c'))
        (args.out / 'Review.html').write_text(html, encoding='utf8')
    for item in data['versions']:
        warnings = sum(bool(r['warnings']) for r in item['surfaces'])
        print(f"{item['label']}: {len(item['surfaces'])} used slots, {warnings} flagged.")
    print('Review:', args.out)


if __name__ == '__main__':
    main()
