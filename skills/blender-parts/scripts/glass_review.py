"""Parts Workshop • inspect a fitted pane, its silhouette and the exported GLB in isolation.

The independent shell-cut study adapts the MIT zstack Vehicle shell, prism, take,
densify and sweep routines. Studio setup adapts the MIT Story91 finish inspector.
See references/vehicle-glass.md and notices/. Input is a verified Workshop fit.
"""
import argparse
import importlib.util
import json
import math
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

loc = importlib.util.spec_from_file_location('workshop_glazing', Path(__file__).with_name('glazing.py'))
g = importlib.util.module_from_spec(loc)
loc.loader.exec_module(g)
w, check = g.w, g.check

# zstack vehicle, 74f7786 • scoped to new, disposable skin meshes.
AXES = {'YZ': (1, 2, 0), 'XZ': (0, 2, 1), 'XY': (0, 1, 2)}


def link(ob, coll=None):
    (coll or bpy.context.scene.collection).objects.link(ob)
    return ob


def mesh_object(name, bm, mats=(), coll=None, smooth=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if smooth is not None:
        for p in me.polygons:
            p.use_smooth = smooth
    return link(bpy.data.objects.new(name, me), coll)


def apply_modifiers(ob):
    """Bake the modifier stack into the mesh without bpy.ops (works headless)."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return ob


def _bool_once(target, cutter, op, solver):
    md = target.modifiers.new('bool', 'BOOLEAN')
    md.operation = op
    md.object = cutter
    md.solver = solver
    if solver == 'EXACT' and hasattr(md, 'use_self'):
        md.use_self = False
    apply_modifiers(target)


def duplicate(ob, name, coll=None):
    d = ob.copy()
    d.data = ob.data.copy()
    d.name = name
    d.data.name = name
    for c in d.users_collection:
        c.objects.unlink(d)
    return link(d, coll or (ob.users_collection[0] if ob.users_collection else None))


def _to3(plane, u, v, w):
    a, b, c = AXES[plane]
    p = [0.0, 0.0, 0.0]
    p[a], p[b], p[c] = u, v, w
    return p


def _ccw(poly):
    area = sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
               for i in range(len(poly)))
    return poly if area > 0 else list(reversed(poly))


def prism(name, poly, plane, lo, hi, coll=None):
    """Closed prism: 2D polygon (u, v) in `plane`, extruded from lo to hi along the third axis."""
    poly = _ccw(poly)
    bm = bmesh.new()
    bot = [bm.verts.new(_to3(plane, u, v, lo)) for u, v in poly]
    top = [bm.verts.new(_to3(plane, u, v, hi)) for u, v in poly]
    n = len(poly)
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot[i], bot[j], top[j], top[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_object(name, bm, coll=coll)


def tube(name, pts, radius, segments=10, coll=None, closed=False):
    """A round tube along a 3D polyline (DRL strips, pipes, stalks)."""
    pts = [Vector(p) for p in pts]
    bm = bmesh.new()
    rings = []
    n = len(pts)
    for i, p in enumerate(pts):
        if closed:
            t = (pts[(i + 1) % n] - pts[i - 1])
        else:
            t = pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]
        t = t.normalized() if t.length > 1e-9 else Vector((0, 1, 0))
        ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        u = t.cross(ref).normalized()
        v = t.cross(u).normalized()
        rings.append([bm.verts.new(p + (u * math.cos(2 * math.pi * k / segments) + v * math.sin(2 * math.pi * k / segments)) * radius)
                      for k in range(segments)])
    last = n if closed else n - 1
    for i in range(last):
        a, b = rings[i], rings[(i + 1) % n]
        for k in range(segments):
            k2 = (k + 1) % segments
            bm.faces.new((a[k], a[k2], b[k2], b[k]))
    if not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_object(name, bm, coll=coll, smooth=True)


def shell(body, mats, wall=0.004):
    """Solid loft -> two nested surfaces `wall` apart. Outer keeps slot 0 (Paint), inner slot 1."""
    me = body.data
    me.materials.clear()
    me.materials.append(mats['Paint'])
    me.materials.append(mats['Interior'])
    md = body.modifiers.new('wall', 'SOLIDIFY')
    md.thickness = wall
    md.offset = -1.0
    md.use_even_offset = False      # even offset explodes at the pinched end-cap centres
    md.material_offset = 1
    md.use_rim = True
    apply_modifiers(body)
    return body


def _densify(poly, step):
    out = []
    n = len(poly)
    for i in range(n):
        (u0, v0), (u1, v1) = poly[i], poly[(i + 1) % n]
        k = max(1, int(((u1 - u0) ** 2 + (v1 - v0) ** 2) ** 0.5 / step))
        out += [(u0 + (u1 - u0) * j / k, v0 + (v1 - v0) * j / k) for j in range(k)]
    return out


def take(body, name, poly, plane, lo, hi, material):
    """Same triangulation and prism in both cuts. Keep the removed wall."""
    cutter = prism('Aperture cutter',poly,plane,lo,hi)
    piece = duplicate(body,name)
    try:
        _bool_once(piece,cutter,'INTERSECT','EXACT')
        _bool_once(body,cutter,'DIFFERENCE','EXACT')
    finally:
        bpy.data.objects.remove(cutter,do_unlink=True)
    check(len(piece.data.polygons) and len(body.data.polygons),'Empty aperture or frame')
    piece.data.materials.clear()
    piece.data.materials.append(material)
    for face in piece.data.polygons:
        face.material_index=0
    return piece


def clean(part):
    bm = bmesh.new()
    try:
        bm.from_mesh(part.data)
        count = len(bm.verts)
        bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00002)
        bm.normal_update()
        for e in bm.edges:
            e.smooth = e.is_manifold and e.calc_face_angle(0.) < math.radians(42)
        for f in bm.faces:
            f.smooth = True
        check(all(e.is_manifold and e.is_contiguous for e in bm.edges), 'Open cut on '+part.name)
        check(bm.calc_volume(signed=True)>0, 'Reversed cut on '+part.name)
        bm.to_mesh(part.data)
        part.data.update()
        part.data.calc_loop_triangles()
        check(all(f.area>1.e-13 for f in part.data.loop_triangles),'Degenerate cut on '+part.name)
        return dict(vertices=len(bm.verts), merged=count-len(bm.verts), triangles=w.snap(part.data))
    finally:
        bm.free()


def aperture(form, out):
    """Cut an extra inspection blank. Geometry stays independent of the original car."""
    glass, ring = g.pane(form)
    n = form.point(0,.5)[1]
    # The inspection coordinate plane faces the sheet. Use an orthogonal local frame
    # to avoid a reflected basis or a near-vertical cutter on a steep windshield.
    v = (form.pos(1.,.5)-form.pos(-1.,.5)).normalized()
    u = v.cross(n).normalized()
    v = n.cross(u).normalized()
    ctr = form.pos(0,.5)
    def frame(p):
        return Vector(((p-ctr).dot(u),(p-ctr).dot(v),(p-ctr).dot(n)))
    contour = [tuple(frame(glass.points[j])[:2]) for j in ring]
    # A perfectly flat span yields many collinear prism vertices. Exact booleans
    # preserve them in the side wall and its n-gon triangulation can collapse.
    # Drop only points within two microns of their segment, in both cuts.
    changed=True
    while changed and len(contour)>3:
        changed=False
        for i,p in enumerate(contour):
            a,c=Vector(contour[i-1]),Vector(contour[(i+1)%len(contour)])
            b=Vector(p)
            t=(b-a).dot(c-a)/max((c-a).length_squared,1.e-16)
            if 0<t<1 and (b-a-t*(c-a)).length<.000002:
                contour.pop(i)
                changed=True
                break
    height, width = max(17,len(form.ts)), max(28,len(form.ss))
    pts = []
    for i in range(height+1):
        for j in range(width+1):
            t,s = 1.14*i/height-.07, 2.12*j/width-1.06
            p = form.pos(s,t)
            tangent = form.pos(s+.001,t)-form.pos(s-.001,t)
            across = form.pos(s,t+.001)-form.pos(s,t-.001)
            pts.append(frame(p+form.lift*across.cross(tangent).normalized()))
    faces=[]
    for i in range(height):
        for j in range(width):
            a=i*(width+1)+j
            faces += [(a,a+width+1,a+width+2),(a,a+width+2,a+1)]
    check(all((pts[b]-pts[a]).cross(pts[c]-pts[a]).z>0 for a,b,c in faces),'Blank folds in projection')
    surface = BVHTree.FromPolygons(pts,faces,all_triangles=True)
    z = [p.z for p in pts]
    lo,hi = min(z)-.085,max(z)+.085
    seal_line=[]
    for x,y in _densify(contour,.015):
        hit,normal,_,_ = surface.ray_cast(Vector((x,y,hi)),Vector((0,0,-1)),hi-lo)
        check(hit is not None,'Opening does not fit the blank')
        seal_line.append(hit+normal*.0012)
    mesh = bpy.data.meshes.new('Fair skin')
    mesh.from_pydata(pts,[],faces)
    mesh.update()
    body = link(bpy.data.objects.new('Frame',mesh))
    mats = {'Paint':bpy.data.materials.new('Reveal • test skin'),
            'Interior':bpy.data.materials.new('Inner return')}
    mats['Paint'].diffuse_color=(.21,.22,.24,1.)
    mats['Interior'].diffuse_color=(.01,.012,.02,1.)
    shell(body,mats,form.thick)
    pane = take(body,'Removed pane',contour,'XY',lo,hi,g.material(form,glass))
    # Preserve the inspection border in the sheet's own projection.
    coords = list(zip(*contour))
    limits = [(min(axis),max(axis)-min(axis)) for axis in coords]
    layer = pane.data.uv_layers.new(name='UVMap')
    for loop in pane.data.loops:
        vertex=pane.data.vertices[loop.vertex_index]
        layer.data[loop.index].uv = tuple((vertex.co[k]-limits[k][0])/limits[k][1] for k in (1,0))
    seal = tube('Projected gasket',seal_line,min(form.seal*.48,.0045),8,closed=True)
    seal.data.materials.append(g.material(form,g.Layer('Surround',1)))
    stats={o.name:clean(o) for o in (body,pane,seal)}
    tree = KDTree(len(body.data.vertices))
    for q in body.data.vertices:
        tree.insert(q.co,q.index)
    tree.balance()
    # Find vertices on both cut walls independently by distance to the cutter lines.
    edges = [(Vector(a),Vector(b)) for a,b in zip(contour,contour[1:]+contour[:1])]
    def on_wall(p):
        for a,b in edges:
            d = b-a
            t = (p-a).dot(d)/max(d.length_squared,1.e-16)
            if -.00001<=t<=1.00001 and (p-a-d*t).length<.000003:
                return True
        return False
    tests = [tree.find(q.co)[2]*1000 for q in pane.data.vertices if on_wall(q.co.xy)]
    check(len(tests)>=len(ring) and max(tests)<=.02,'Independent cut failed its rim match')
    report = dict(surfaces=stats, rim_samples=len(tests), max_gap_mm=round(max(tests),6))
    # Convert the study from cutting coordinates back to the asset's real coordinates.
    for obj in (body,pane,seal):
        for vert in obj.data.vertices:
            a,b,c=vert.co
            vert.co = ctr+u*a+v*b+n*c
        obj.data.update()
    bpy.context.view_layer.update()
    a,parts = w.workbench([body,pane,seal],'objects')
    w.save_graph(a,parts,out/'Aperture.blend')
    return report


# Adapted from Story91's strip-light finish inspection, 68434a8.
def aim(obj, target):
    obj.rotation_euler = (target - obj.location).to_track_quat('-Z', 'Y').to_euler()


def light(name, position, target, energy, width, height):
    data=bpy.data.lights.new(name, 'AREA')
    data.shape='RECTANGLE'
    data.energy=energy
    data.size=width
    data.size_y=height
    obj=bpy.data.objects.new(name,data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location=position
    aim(obj, target)


def bounds(objects):
    pts=[obj.matrix_world @ Vector(p) for obj in objects for p in obj.bound_box]
    return (Vector([min(p[i] for p in pts) for i in range(3)]),
            Vector([max(p[i] for p in pts) for i in range(3)]))


def check_import(file, fit):
    w.source(file)
    meshes = [q for q in bpy.context.scene.objects if q.type=='MESH']
    check(len(meshes)==1,'Expected a single exterior')
    obj = meshes[0]
    m = obj.data
    count = w.snap(m)
    check(count==fit['preview']['triangles'] and len(m.materials)==1, 'Re-import changed the exterior')
    box=w.bbox(obj)
    delta=max((Vector(a)-Vector(b)).length for a,b in zip(box,fit['preview']['bounds_m']))
    check(delta<.00002, 'Re-import changed orientation or scale')
    check(m.uv_layers.active and all(t.area>1e-13 for t in m.loop_triangles),'Invalid preview geometry')
    zones={}
    uv=m.uv_layers.active.data
    for tri in m.loop_triangles:
        coords=[uv[j].uv for j in tri.loops]
        zone=int(min(p.x for p in coords)/2)
        check(all(zone*2-.0001<=p.x<=zone*2+1.0001 and -.0001<=p.y<=1.0001 for p in coords),
              'Mixed exterior zones or invalid wraps')
        zones[zone]=zones.get(zone,0)+1
    check(all(0.99<q.vector.length<1.01 for q in m.corner_normals),'Invalid exported normals')
    return dict(triangles=count, zones=zones, max_bounds_delta_mm=round(delta*1000.,6))


def strips(path, form, out, pixels):
    w.source(path)
    body, parts=w.find_assembly()
    names=[form.name,form.name+' • gasket',form.name+' • reveal']
    targets=[next(p for p in parts if p[w.TAG]==name) for name in names]
    scene=bpy.context.scene
    for obj in scene.objects:
        obj.hide_render = obj not in targets
    for obj in targets:
        obj.hide_set(False)
        obj.hide_render=False
    scene.render.engine='CYCLES'
    scene.cycles.samples=12
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=3
    scene.render.resolution_x=pixels
    scene.render.resolution_y=round(pixels*.54)
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.film_transparent=False
    scene.view_settings.view_transform='AgX'
    scene.world=bpy.data.worlds.new('Reflection studio')
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get('Background')
    bg.inputs['Strength'].default_value=.22
    bg.inputs['Color'].default_value=(.11,.15,.19,1.)
    low,high=bounds(targets)
    target=(low+high)*.5
    scale=float(max(form.width,form.height*1.83))
    normal=form.point(0,.5)[1]
    across=(form.pos(1.,.5)-form.pos(-1.,.5)).normalized()
    up=normal.cross(across).normalized()
    camera=bpy.data.cameras.new('Pane camera')
    cam=bpy.data.objects.new('Pane camera',camera)
    scene.collection.objects.link(cam)
    scene.camera=cam
    camera.type='ORTHO'
    cam.location=target+(normal+across*.32+up*.17)*scale*1.8
    look = (cam.location-target).normalized()
    right = up.cross(look).normalized()
    top = look.cross(right).normalized()
    cam.rotation_euler=Matrix((right,top,look)).transposed().to_euler()
    ratio = scene.render.resolution_x/scene.render.resolution_y
    view = [o.matrix_world@v.co-target for o in targets for v in o.data.vertices]
    camera.ortho_scale=2.24*max(max(abs(p.dot(right)),ratio*abs(p.dot(top))) for p in view)
    # Parallel strip sources reveal tangent discontinuities at the actual viewing angle.
    for i,offset in enumerate((-.62,-.34,-.06)):
        light('Strip %02d'%i,target+scale*(normal+across*offset-up*.16),target,36*scale**2,.044*scale,1.7*scale)
    light('Fill',target+scale*(normal*.5+across*.64+up*.86),target,24*scale**2,.70*scale,.55*scale)
    def render(stem):
        scene.render.filepath=str(out/(stem+'.png'))
        bpy.ops.render.render(write_still=True)
        check((out/(stem+'.png')).stat().st_size>1000,'Inspection render failed')
    render('01-Fitted')
    diagnostic=bpy.data.materials.new('Dark inspection gloss')
    diagnostic.use_nodes=True
    shader=diagnostic.node_tree.nodes.get('Principled BSDF')
    for key,val in {'Base Color':(.048,.075,.097,1.),'Metallic':.56,'Roughness':.13,
                    'Coat Weight':.35,'Coat Roughness':.12}.items():
        shader.inputs[key].default_value=val
    targets[0].data.materials[0]=diagnostic
    render('02-StripCheck')
    return ['01-Fitted.png','02-StripCheck.png']


def run(folder, dest, pane_index=0, pixels=0):
    check(bpy.app.background,'Run the inspection in a separate background Blender process')
    folder, dest = Path(folder).resolve(), Path(dest).resolve()
    check(not dest.exists(),'Choose a new review folder')
    fit = w.decode(folder/'Fit.json')
    spec = fit['recipe']['panes']
    check(0<=pane_index<len(spec),'Unknown pane index')
    check(not pixels or 512<=pixels<=4096,'Choose 512..4096 pixels or omit the optional strip render')
    form=g.Form(spec[pane_index])
    blend, glb = folder/'Fitted.blend',folder/'Glazing.glb'
    check(w.digest(blend)==fit['workshop_sha256'] and w.digest(glb)==fit['preview']['sha256'],
          'The review inputs differ from the saved fit')
    report = dict(name=form.name, imported=check_import(glb,fit))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    dest.mkdir(parents=True)
    report['cut'] = aperture(form,dest)
    w.source(dest/'Aperture.blend')
    w.validate(*w.find_assembly(),unchanged=True)
    if pixels:
        report['images'] = strips(blend,form,dest,pixels)
    check(w.digest(blend)==fit['workshop_sha256'] and w.digest(glb)==fit['preview']['sha256'],
          'A source file changed during review')
    (dest/'Inspection.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print('PANE CHECK OK',form.name,report['cut']['rim_samples'],'independent rim vertices',flush=True)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fit')
    parser.add_argument('dest')
    parser.add_argument('--index',type=int,default=0)
    parser.add_argument('--strips',type=int,default=0)
    opts=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    run(opts.fit, opts.dest, opts.index, opts.strips)
