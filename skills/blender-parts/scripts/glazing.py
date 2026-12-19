"""Fitted automotive glazing for a static Parts Workshop copy. Blender 5.x.

Use the section loft, matching contact edges and conformal seal together.
Design credits and MIT notices are in references/vehicle-glass.md and notices/.
The source file and the source meshes are never saved over.
"""
import argparse
import importlib.util
import json
import math
from pathlib import Path
import sys

import bmesh
import numpy as np
import bpy
from mathutils import Matrix, Vector as V
from mathutils.bvhtree import BVHTree


def sibling(file):
    spec = importlib.util.spec_from_file_location('bp_glass_' + file, Path(__file__).with_name(file + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


w = sibling('workshop')
check = w.check
MM = .001
EPS = 1.e-4


def numbers(row, size):
    check(isinstance(row, list) and len(row) == size and all(
        type(q) in (float, int) and math.isfinite(q) for q in row), f'Expected {size} finite numbers')
    return row


def legal(obj, keys, required=()):
    check(isinstance(obj, dict), 'Expected a JSON object')
    check(not set(obj).difference(keys), 'Unexpected keys ' + str(set(obj).difference(keys)))
    check(set(required) <= obj.keys(), 'Missing keys ' + str(set(required).difference(obj)))


def lerp_section(rows, t):
    """C1 loft with one-sided slopes at the header and cowl. Stations are equally spaced."""
    u = t * (len(rows) - 1)
    i = max(0, min(len(rows)-2, math.floor(u)))
    k = u - i
    a, b = rows[i:i+2]
    m0 = (b-rows[i-1])*.5 if i else (4*b-3*a-rows[2])*.5
    m1 = (rows[i+2]-a)*.5 if i+2 < len(rows) else (3*b-4*a+rows[i-1])*.5
    return a + k*(m0 + k*(3*(b-a)-2*m0-m1 + k*(m0+m1-2*(b-a))))


def distrib(count, frac, rounded):
    ends = [i*frac/rounded for i in range(rounded)]
    core = [frac + (1.-2.*frac)*i/count for i in range(count+1)]
    return ends + core + [1.-f for f in reversed(ends)]


class Form:
    """Profile first. Local +X points forward, Y crosses the pane, Z points up."""
    def __init__(self, spec):
        legal(spec, ('name', 'rows_mm', 'basis', 'origin_mm', 'grid', 'corner_mm',
                     'lift_mm', 'thickness_mm', 'seal_mm', 'bezel_mm', 'limits_mm', 'tint', 'rails', 'drift_mm', 'position', 'guards_mm'),
              ('name', 'rows_mm', 'limits_mm'))
        self.name = spec['name']
        check(isinstance(self.name, str) and 0 < len(self.name.strip()) and len(self.name.encode()) <= 35,
              'Give each pane a short, distinct name')
        rows = spec['rows_mm']
        check(isinstance(rows, list) and 3 <= len(rows) <= 64, 'Need 3 to 64 evenly spaced stations')
        drift = spec.get('drift_mm', [[0,0,0] for _ in rows])
        check(isinstance(drift,list) and len(drift)==len(rows), 'Each station needs a matching drift row')
        self.rows = [np.array(numbers(r, 6)+numbers(d,3), dtype=float)*MM for r,d in zip(rows,drift)]
        self.zone = {'front':0,'side':6,'rear':7}.get(spec.get('position','front'))
        check(self.zone is not None, 'Unknown glass position')
        # Raised guards can be fused to an opaque donor. Count every covered ray separately.
        self.guards = spec.get('guards_mm')
        if self.guards is not None:
            height, exposed, crossing = numbers(self.guards,3)
            check(2 < height < 200 and .1 <= exposed <= .99 and 0 <= crossing < .1,
                  'Supply guard height in mm, minimum exposed fraction and maximum transition fraction')
        check(all(r[2] > .02 for r in self.rows), 'Invalid half width')
        self.origin = V(numbers(spec.get('origin_mm', [0,0,0]), 3)) * MM
        basis = spec.get('basis', [[1,0,0],[0,1,0],[0,0,1]])
        check(isinstance(basis,list) and len(basis)==3, 'Expected exactly three basis vectors')
        self.axes = Matrix([numbers(axis, 3) for axis in basis]).transposed()
        check(len(self.axes.col) == 3 and self.axes.is_orthogonal and
              abs(self.axes.determinant()-1) < 1.e-5, 'Basis must be right-handed and orthonormal')
        cols, rows, end = numbers(spec.get('grid', [24,10,3]), 3)
        check(all(type(x) is int for x in [cols, rows, end]) and
              4 <= cols <= 128 and 4 <= rows <= 128 and 2 <= end <= 12, 'Invalid grid')
        radius, self.lift, self.thick, self.seal, self.bezel = [
            x*MM for x in numbers([spec.get(k, v) for k,v in (
                ('corner_mm', 35), ('lift_mm', 4), ('thickness_mm', 3.8),
                ('seal_mm', 10), ('bezel_mm', 4))], 5)]
        check(.00025 < self.thick < .03 and 0 < self.lift < .08 and
              .001 <= self.seal <= .05 and .001 <= self.bezel <= .04, 'Invalid thickness, lift or trim')
        self.limits = numbers(spec['limits_mm'], 2)
        check(0 < self.limits[0] < self.limits[1] < 100., 'Need positive min/max fit limits in mm')
        self.rails = spec.get('rails', [])
        check(isinstance(self.rails,list) and len(self.rails)<=32, 'Expected a list of up to 32 trim rails')
        self.tint = numbers(spec.get('tint', [.013,.039,.061]), 3)
        check(all(0 <= c <= 1 for c in self.tint), 'Tint is linear RGB in [0,1]')
        span = self.pos(0,1) - self.pos(0,0)
        self.width = float(sum(row[2] for row in self.rows)*2/len(self.rows))
        self.height = span.length
        check(.003 < radius < .24*min(self.width, self.height), 'Corner radius does not fit')
        self.rx = 2*radius/self.width
        self.ry = radius/self.height
        self.ss = [2*x - 1 for x in distrib(cols, .5*self.rx, end)]
        self.ts = distrib(rows, self.ry, end)

    def pos(self, s, t):
        x, z, half, dx, dz, dz4, xs, y0, zs = lerp_section(self.rows, t)
        return self.origin + self.axes @ V((x+xs*s+dx*s*s, y0+half*s, z+zs*s+s*s*(dz+dz4*s*s)))

    def point(self, s, t):
        # A small square-to-disk map at each corner leaves straight sections unchanged.
        a = max(0., 1-(1-abs(s))/self.rx)
        b = max(0., 1-min(t, 1-t)/self.ry)
        s -= math.copysign(self.rx*a*(1-math.sqrt(1-.5*b*b)), s)
        t -= math.copysign(self.ry*b*(1-math.sqrt(1-.5*a*a)), t-.5)
        _, _, half, dx, dz, dz4, xs, _, zs = lerp_section(self.rows, t)
        ds = self.axes @ V((xs+2*dx*s, half, zs+2*s*(dz+2*dz4*s*s)))
        x,z,h,k,d,e,xs,y0,zs = (lerp_section(self.rows, t+EPS) - lerp_section(self.rows, t-EPS))/(2*EPS)
        dt = self.axes @ V((x+xs*s+k*s*s, y0+h*s, z+zs*s+s*s*(d+e*s*s)))
        n = dt.cross(ds).normalized()
        check(n.length > .999, 'Singular surface station')
        return self.pos(s,t) + n*self.lift, n, ((s+1)*.5, 1-t)

    def landmarks(self):
        def mm(v):
            return [round(1000*c,3) for c in v]
        return dict(header_mm=mm(self.pos(0,0)), cowl_mm=mm(self.pos(0,1)),
                    stations=[dict(left_mm=mm(self.pos(-1, f)), middle_mm=mm(self.pos(0,f)),
                                   right_mm=mm(self.pos(1,f))) for f in (0,.25,.5,.75,1)],
                    pitch_deg=round(math.degrees(math.atan2(self.rows[0][1]-self.rows[-1][1],
                                                            self.rows[-1][0]-self.rows[0][0])),3))


class Layer:
    """Closed editable part with an explicit set of faces for the lightweight preview."""
    def __init__(self, label, zone):
        self.label, self.zone = label, zone
        self.points, self.normals, self.uv, self.faces, self.live = [], [], [], [], []

    def vert(self, p, n, uv):
        self.points.append(p)
        self.normals.append(n)
        self.uv.append(uv)
        return len(self.points)-1

    def face(self, ids, export=True):
        self.faces.append(tuple(ids))
        if export:
            self.live.append(self.faces[-1])

    def closed(self):
        bm = bmesh.new()
        try:
            vs = [bm.verts.new(p) for p in self.points]
            for f in self.faces:
                bm.faces.new([vs[j] for j in f])
            bm.normal_update()
            check(all(e.is_manifold and e.is_contiguous and e.calc_length() > .00001 for e in bm.edges),
                  'Open, reversed or collapsed edge on ' + self.label)
            check(all(p.calc_area() > 1.e-11 for p in bm.faces), 'Degenerate face on ' + self.label)
            volume = bm.calc_volume(signed=True)
            check(volume > 0, 'Reversed shell on ' + self.label)
            bmesh.ops.triangulate(bm, faces=list(bm.faces))
            bm.faces.index_update()
            bm.faces.ensure_lookup_table()
            tree = BVHTree.FromBMesh(bm)
            check(not any(i<j and set(bm.faces[i].verts).isdisjoint(bm.faces[j].verts)
                          for i,j in tree.overlap(tree)), 'Self-intersection on ' + self.label)
            return dict(name=self.label, volume_cm3=round(volume*1.e6, 3),
                        closed=True, triangles=len(bm.faces), exterior_triangles=triangles(self.live))
        finally:
            bm.free()



def triangles(faces):
    return sum(len(face)-2 for face in faces)


def rail(spec):
    """Closed station loft for the cowl, wiper blades or channels. No executable recipes."""
    legal(spec, ('name','finish','sections_mm'), ('name','finish','sections_mm'))
    name = spec['name']
    check(type(name) is str and 0 < len(name.strip()) and len(name.encode())<=44, 'Invalid rail name')
    zone = {'rubber':1,'reveal':2,'cowl':3,'blade':4,'arm':5}.get(spec['finish'])
    check(zone is not None, 'Unknown rail finish')
    sections = spec['sections_mm']
    check(isinstance(sections,list) and 2 <= len(sections) <= 256, 'Expected 2..256 closed cross sections')
    check(all(isinstance(row,list) for row in sections), 'Each section is a ring of points')
    rows, cols = len(sections), len(sections[0])
    check(3 <= cols <= 32 and all(len(r)==cols for r in sections), 'Ring size must stay the same')
    rings = [[V(numbers(xyz,3))*MM for xyz in row] for row in sections]
    layer = Layer(name,zone)
    for i, row in enumerate(rings):
        for j, p in enumerate(row):
            a = (p-row[j-1]).normalized()
            b = (row[(j+1)%cols]-p).normalized()
            path = rings[min(i+1,rows-1)][j]-rings[max(0,i-1)][j]
            n = (a+b).cross(path).normalized()
            check(n.length>.99,'Folded or repeated rail section in '+name)
            layer.vert(p,n,(i/(rows-1),j/(cols-1)))
    for i in range(rows-1):
        for j in range(cols):
            a, b = i*cols+j, i*cols+(j+1)%cols
            layer.face((a,b,b+cols,a+cols))
    layer.face(reversed(range(cols)))
    layer.face(range((rows-1)*cols,rows*cols))
    return layer

def pane(form):
    """Sample every vertex on the curved surface, including those near the rounded corners."""
    glass = Layer(form.name, form.zone)
    h, k = len(form.ts), len(form.ss)
    for t in form.ts:
        for s in form.ss:
            glass.vert(*form.point(s,t))
    count = h*k
    for i in range(count):
        n = glass.normals[i]
        glass.vert(glass.points[i] - n*form.thick, -n, glass.uv[i])
    for i in range(h-1):
        for j in range(k-1):
            a = i*k+j
            face = (a,a+k,a+k+1,a+1)
            check((glass.points[a+k]-glass.points[a]).cross(glass.points[a+1]-glass.points[a]).dot(
                   glass.normals[a]) > 1.e-10, 'Folded panel or inconsistent stations')
            glass.face(face)
            glass.face([v+count for v in reversed(face)], False)
    ring = (list(range(0,(h-1)*k,k)) + list(range((h-1)*k,h*k-1)) +
            list(range(h*k-1,k-1,-k)) + list(range(k-1,0,-1)))
    for a,b in zip(ring, ring[1:]+ring[:1]):
        glass.face((a,a+count,b+count,b), False)
    return glass, ring


def seam(glass, ring):
    """The actual aperture loop is the common boundary. Sweep the outward co-normal."""
    line = []
    for j,i in enumerate(ring):
        p, n = glass.points[i], glass.normals[i]
        prev = (p-glass.points[ring[j-1]]).normalized()
        after = (glass.points[ring[(j+1)%len(ring)]]-p).normalized()
        lateral = (prev+after).cross(n).normalized()
        check(lateral.length > .99, 'Reversing tangent on the aperture')
        line.append((p, n, lateral))
    return line


def sweep(label, zone, line, profile):
    part = Layer(label, zone)
    count = len(line)
    length = [0.]
    for j, (p,n,side) in enumerate(line):
        length.append(length[-1]+(p-line[(j+1)%count][0]).length)
    for k, (width, height) in enumerate(profile):
        a,b = profile[k-1], profile[(k+1)%len(profile)]
        prev = (V((width,height))-V(a)).normalized()
        nxt = (V(b)-V((width,height))).normalized()
        dx, dz = (prev+nxt).normalized()
        for j, (p,n,side) in enumerate(line):
            part.vert(p+width*side+height*n, (dx*n-dz*side).normalized(),
                      (length[j]/length[-1], k/(len(profile)-1)))
    for k in range(len(profile)):
        for j in range(count):
            nxt = (j+1)%count
            a,b = k*count, (k+1)%len(profile)*count
            part.face((a+j,b+j,b+nxt,a+nxt), k < len(profile)-2)
    return part


def build_layers(f):
    glass, ring = pane(f)
    line = seam(glass, ring)
    a, b = f.seal, f.bezel
    peak = min(.0028, a*.24)
    skirt = max(.014, f.thick+.004, f.lift+.009)
    # A softly convex rubber lip captures the laminated edge. Its outer shoulder seats
    # the return of the narrow metal reveal. Shared contact loops are exactly coincident.
    seal = sweep(f.name+' • gasket', 1, line, [
        (0.,0.), (.12*a,.69*peak), (.36*a,peak), (.74*a,.85*peak),
        (a,.35*peak), (a-.08*a,-skirt), (.06*a,-skirt)])
    trim = sweep(f.name+' • reveal', 2, line, [
        (a,.35*peak), (a+.24*b,.79*peak), (a+.73*b,.67*peak), (a+b,-.002),
        (a+b,-skirt), (a+.1*b,-skirt)])
    def error(points, other):
        return max((p-q).length for p,q in zip(points, other))*1000.
    n = len(ring)
    joint = max(error([glass.points[i] for i in ring], seal.points[:n]),
                error(seal.points[4*n:5*n], trim.points[:n]))
    check(joint <= .02, 'Contact loop deviates by more than 0.02 mm')
    return [glass,seal,trim], dict(points_per_edge=n, max_gap_mm=round(joint,6))


def donor(parts, labels):
    check(isinstance(labels,list) and labels and all(type(v) is str for v in labels), 'Name the backing parts')
    check(len(labels)==len(set(labels)), 'Duplicate backing name')
    points, faces = [], []
    for name in labels:
        chosen = [p for p in parts if p[w.TAG]==name]
        check(len(chosen)==1, 'Backing part missing or ambiguous: '+name)
        obj = w.evaluate(chosen[0])
        mesh = obj.data
        mesh.calc_loop_triangles()
        first = len(points)
        points.extend(obj.matrix_world @ q.co for q in mesh.vertices)
        faces.extend(tuple(first+i for i in t.vertices) for t in mesh.loop_triangles)
    return BVHTree.FromPolygons(points, faces, all_triangles=True)


def fit(form, glass, tree):
    """Ray-test the real panel vertices and both triangles in every cell against the donor."""
    gaps, separated = [], []
    def test(p,n):
        ray = max(form.limits[1]+2, form.guards[0]+2 if form.guards else 0)*MM
        q, normal, index, length = tree.ray_cast(p+n*ray, -n, ray*2)
        check(q is not None, f'{form.name}: no backing under {tuple(round(v,4) for v in p)}')
        distance = (length-ray)*1000.
        # A detached louver can hide a measurable backing. Keep the first hit for
        # coverage and probe the opposite direction from the pane for the backing.
        if form.guards and distance < -form.limits[0]:
            underneath, nn, _, depth = tree.ray_cast(p, -n, (form.limits[1]+2)*MM)
            if underneath is not None and nn.dot(n) > .84:
                separated.append(depth*1000.)
        gaps.append(distance)
    for j in range(len(glass.points)//2):
        test(glass.points[j], glass.normals[j])
    for a,b,c,d in glass.live:
        for ids in ((a,b,c),(a,c,d),(a,b,d),(b,c,d)):
            test(sum((glass.points[i] for i in ids), V())/3,
                 sum((glass.normals[i] for i in ids), V()).normalized())
    counts = dict(tested=len(gaps))
    if form.guards:
        height, exposed, crossing = form.guards
        total = len(gaps)
        covered = sum(v <= -form.limits[0] for v in gaps)
        transitions = sum(abs(v) < form.limits[0] for v in gaps)
        counts.update(guard_hits=covered, transitions=transitions,
                      backing_hits_below_guards=len(separated), furthest_guard_mm=round(max(0,-min(gaps)),4))
        check(min(gaps)>=-height and transitions/total <= crossing and
              (total-covered-transitions+len(separated))/total >= exposed, f'{form.name}: guard mask exceeds limits: {counts}')
        counts.update(exposed=total-covered-transitions)
        separated_good = [v for v in separated if v>=form.limits[0]]
        counts.update(shallow_under_guard=len(separated)-len(separated_good))
        check((total-covered-transitions+len(separated_good))/total >= exposed,
              'Insufficient backing samples at working clearance')
        gaps = [v for v in gaps if v >= form.limits[0]] + separated_good
    stats = dict(**counts, samples=len(gaps), min_mm=round(min(gaps),4), median_mm=round(float(np.median(gaps)),4),
                 p95_mm=round(float(np.percentile(gaps,95)),4), max_mm=round(max(gaps),4))
    check(min(gaps)>=form.limits[0] and max(gaps)<=form.limits[1],
          f'{form.name}: clearance outside {form.limits} mm. Measured {stats}')
    return stats


def material(form, layer):
    mat = bpy.data.materials.new('Glass | '+layer.label)
    mat.use_nodes = True
    z = layer.zone
    z = (0,1,2,1,1,2,0,0)[z]
    rgba = (*(form.tint, (.006,.008,.012), (.16,.19,.23))[z], 1.)
    mat.diffuse_color, mat.roughness, mat.metallic = rgba, (.135,.43,.24)[z], (0.,0.,.84)[z]
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    p = nodes.get('Principled BSDF')
    for key, value in (('Base Color',rgba), ('Roughness',mat.roughness), ('Metallic',mat.metallic),
                       ('IOR',1.52), ('Coat Weight',(.28,0.,.08)[z]), ('Coat Roughness',.095)):
        p.inputs[key].default_value = value
    if z:
        return mat
    def add(kind, x, y):
        node = nodes.new('ShaderNode'+kind)
        node.location = (x,y)
        return node
    def op(name, a, b, x, y):
        node = add('Math',x,y)
        node.operation = name
        for socket, val in zip(node.inputs, (a,b)):
            if isinstance(val, (float,int)):
                socket.default_value = val
            else:
                link(val,socket)
        return node.outputs[0]
    uv = add('UVMap', -1620, 330)
    uv.uv_map = 'UVMap'
    separate = add('SeparateXYZ', -1420, 330)
    link(uv.outputs[0],separate.inputs[0])
    edge = []
    for axis, span in enumerate((form.width,form.height)):
        y = 520-axis*420
        at = separate.outputs[axis]
        other = op('SUBTRACT',1.,at,-1230,y)
        near = op('MINIMUM',at,other,-1040,y)
        edge.append(op('MULTIPLY',near,span,-850,y))
    dist = op('MINIMUM',*edge,-655,390)
    ramp = add('ValToRGB',-460,390)
    ramp.label = 'Ceramic border • 12 mm'
    ramp.color_ramp.interpolation = 'EASE'
    black, tint = ramp.color_ramp.elements
    black.position, black.color = .010, (.0018,.0026,.004,1.)
    tint.position, tint.color = .014, rgba
    link(dist,ramp.inputs[0])
    link(ramp.outputs[0],p.inputs['Base Color'])
    return mat


def mesh_object(name, points, faces, uv, normals, coll, custom=True):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points,[],faces)
    check(not mesh.validate(verbose=False), 'Invalid geometry '+name)
    mesh.update()
    layer = mesh.uv_layers.new(name='UVMap')
    for loop in mesh.loops:
        layer.data[loop.index].uv = uv[loop.vertex_index]
    for poly in mesh.polygons:
        poly.use_smooth = True
    if custom:
        mesh.normals_split_custom_set_from_vertices(normals)
    obj = bpy.data.objects.new(name,mesh)
    coll.objects.link(obj)
    return obj


def attach(a, parts, prepared):
    """Preserve existing graph nodes. Append only the new editable branches."""
    mod = next(m for m in a.modifiers if m.type=='NODES' and m.node_group)
    tree = mod.node_group
    joins = [q for q in tree.nodes if q.bl_idname=='GeometryNodeJoinGeometry']
    check(len(joins)==1 and tree.users==1, 'Expected one private Workshop join node')
    coll = bpy.data.collections.new('Parts | Fitted glazing')
    bpy.context.scene.collection.children.link(coll)
    added = []
    old = {obj[w.TAG] for obj in parts}
    for form, layer in prepared:
        check(layer.label not in old, 'Duplicate part: '+layer.label)
        old.add(layer.label)
        obj = mesh_object('Edit | '+layer.label, layer.points, layer.faces, layer.uv, layer.normals, coll)
        obj.data.materials.append(material(form, layer))
        obj[w.TAG] = layer.label
        obj['Source mesh'] = 'Workshop section loft'
        obj['Source faces'] = 0
        obj['WorkshopDesign'] = 'Fitted glass'
        obj['GlazingZone'] = layer.zone
        obj.hide_set(True)
        obj.hide_render = True
        added.append(obj)
    # Use the same explode socket as the donor. A zero translation leaves the fitted part
    # in the body's world space even if the Workshop assembly has a nonzero transform.
    for i, obj in enumerate(added):
        offset = -len(parts)*210 - i*370
        frame = tree.nodes.new('NodeFrame')
        frame.label = obj[w.TAG]
        frame.label_size = 22
        frame.use_custom_color = True
        frame.color = (.055,.19,.23)
        def node(kind,x,y):
            item = tree.nodes.new(kind)
            item.parent = frame
            item.location = (x,y)
            return item
        src = node('GeometryNodeObjectInfo',0,0)
        src.transform_space = 'RELATIVE'
        src.inputs['Object'].default_value = obj
        src.inputs['As Instance'].default_value = False
        ctrl = node('NodeGroupInput',0,-210)
        delta = node('ShaderNodeVectorMath',208,-53)
        delta.operation = 'SCALE'
        delta.inputs[0].default_value = prepared[i][0].axes @ V((.46,0,.62)) * (1.3+(i%3)*.51)
        move = node('GeometryNodeTransform',427,0)
        link = tree.links.new
        link(ctrl.outputs['Explode'],delta.inputs['Scale'])
        link(delta.outputs['Vector'],move.inputs['Translation'])
        link(src.outputs['Geometry'],move.inputs['Geometry'])
        link(move.outputs['Geometry'],joins[0].inputs['Geometry'])
        frame.location = (-620, offset)
    a['WorkshopParts'] = json.dumps([o[w.TAG] for o in parts+added], ensure_ascii=False)
    bpy.context.view_layer.update()
    return w.find_assembly()


def exterior(prepared, path):
    """One opaque material, UV0.x bands 0/2/4. No hidden backs, collision or donor meshes."""
    check(not path.exists(), 'Preview GLB exists')
    xyz, norms, uvs, faces = [], [], [], []
    for form, part in prepared:
        convert = {}
        for face in part.live:
            for i in face:
                if i not in convert:
                    convert[i] = len(xyz)
                    xyz.append(part.points[i])
                    norms.append(part.normals[i])
                    x,y = part.uv[i]
                    uvs.append((x+2*part.zone,y))
            faces.append(tuple(convert[v] for v in face))
    obj = mesh_object('WorkshopGlazing', xyz, faces, uvs, norms, bpy.context.scene.collection)
    mat = bpy.data.materials.new('WorkshopGlassUV')
    mat.diffuse_color = (.02,.04,.055,1)
    mat.roughness = .17
    obj.data.materials.append(mat)
    try:
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        done = bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True,
                    export_yup=True, export_materials='EXPORT', export_normals=True, export_texcoords=True,
                    export_cameras=False, export_lights=False, export_skins=False, export_animations=False)
        check('FINISHED' in done and path.is_file(), 'GLB export failed')
        w.glb_summary(path,{})
        with path.open('rb') as stream:
            stream.seek(12)
            length = int.from_bytes(stream.read(4),'little')
            check(stream.read(4)==b'JSON','Invalid GLB')
            data = json.loads(stream.read(length))
        [mesh] = data['meshes']
        [prim] = mesh['primitives']
        check({'POSITION','NORMAL','TEXCOORD_0'} <= prim['attributes'].keys(), 'Missing preview attributes')
        check(data['accessors'][prim['indices']]['count']==triangles(faces)*3, 'Preview triangle mismatch')
        return dict(file=path.name, triangles=triangles(faces), sha256=w.digest(path), bounds_m=w.bounds(xyz),
                    uv0='U=0..1 pane, 2..3 gasket, 4..5 reveal, 6..7 cowl, 8..9 blade, 10..11 arm, 12..13 side glass, 14..15 back glass. GLB V=0 header, 1 cowl.', material_slots=1)
    finally:
        mesh = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(mesh)
        bpy.data.materials.remove(mat)


def run(source, recipe, out):
    source, recipe, out = (Path(f).resolve() for f in (source, recipe, out))
    check(bpy.app.background,'Use the sidebar or launch Blender in background mode to protect the open scene')
    check(source.is_file() and source.suffix.lower()=='.blend', 'Use a Workshop .blend file')
    check(not out.exists(), 'Choose a new output directory')
    config = w.decode(recipe)
    legal(config, ('backing', 'panes', 'source_sha256', 'max_exterior_triangles'), ('backing','panes'))
    original = w.digest(source)
    check(config.get('source_sha256', original)==original, 'Recipe refers to a different source revision')
    check(isinstance(config['panes'],list) and 1<=len(config['panes'])<=12, 'Expected 1..12 panes')
    forms = [Form(item) for item in config['panes']]
    check(len({form.name for form in forms})==len(forms), 'Duplicate pane name')
    w.source(source)
    check(abs(bpy.context.scene.unit_settings.scale_length-1.)<1.e-6, 'Use metre-scale source geometry')
    a, parts = w.find_assembly()
    stock = w.validate(a,parts)
    tree = donor(parts, config['backing'])
    checks, prepared = [], []
    for form in forms:
        layers, edges = build_layers(form)
        layers.extend(rail(spec) for spec in form.rails)
        reports = [layer.closed() for layer in layers]
        stats = fit(form,layers[0],tree)
        checks.append(dict(name=form.name, landmarks=form.landmarks(), contact=edges, clearance=stats,
                           layers=reports))
        prepared.extend((form, layer) for layer in layers)
    tris = sum(triangles(layer.live) for _, layer in prepared)
    budget = config.get('max_exterior_triangles',tris)
    check(type(budget) is int and tris <= budget, f'Exterior has {tris} triangles, limit is {budget}')
    a, assembled = attach(a, parts, prepared)
    a['WorkshopGlazing'] = json.dumps(config, ensure_ascii=False)
    derived = w.validate(a,assembled)
    check(derived['triangles']==stock['triangles']+sum(triangles(p.faces) for _,p in prepared),
          'Assembly changed outside the insert')
    out.mkdir(parents=True)
    file = out/'Fitted.blend'
    preview = exterior(prepared, out/'Glazing.glb')
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = a
    a.select_set(True)
    w.save_graph(a,assembled,None)
    w.layout(a,derived['bounds'])
    # Start on the owning vehicle, retaining its color artwork in solid texture view.
    if any(im.source=='FILE' and im.filepath for im in bpy.data.images):
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type=='VIEW_3D':
                    view=area.spaces.active
                    view.shading.color_type='TEXTURE'
                    view.region_3d.view_rotation=(forms[0].axes @ V((-1.7,-1.23,-.81))).to_track_quat('-Z','Y')
                    view.region_3d.view_perspective='ORTHO'
    result=bpy.ops.wm.save_as_mainfile(filepath=str(file),compress=True,copy=True,relative_remap=True)
    check('FINISHED' in result and file.is_file(),'Failed to save the fitted Workshop')
    w.source(file)
    a, assembled = w.find_assembly()
    restored = w.validate(a, assembled)
    check(restored['triangles']==derived['triangles'] and restored['bounds']==derived['bounds'],
          'Saved assembly did not round-trip')
    for img in bpy.data.images:
        if img.source=='FILE' and img.filepath and not img.packed_file:
            check(Path(bpy.path.abspath(img.filepath)).is_file(), 'Missing image '+img.name)
    check(w.digest(source)==original, 'Source file changed while fitting')
    report = dict(source=source.name, source_sha256=original, recipe=config, before=stock, after=restored,
                  panes=checks, preview=preview, workshop=file.name, workshop_sha256=w.digest(file), reopened=True)
    (out/'Fit.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
    print('GLAZING OK',source.name,len(checks),'panes,',tris,'exterior triangles',flush=True)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('recipe')
    parser.add_argument('out')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    run(args.source,args.recipe,args.out)
