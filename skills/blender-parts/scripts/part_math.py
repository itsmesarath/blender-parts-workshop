"""Dimensioned parts for Blender. No scene or file side effects. Geometry uses NumPy.
The optional mesh_report function uses Blender mathutils.

Use one length unit throughout. Angles explicitly marked degrees use degrees.
A planar outline is CCW and not repeated at its endpoint. Offsets are outwards.
"""
from bisect import bisect_right
from math import acos, ceil, comb, cos, degrees, pi, sin, sqrt
import numpy as np


def require(test, message):
    if not test:
        raise ValueError(message)


def numbers(v):
    a = np.asarray(v, dtype=float)
    require(np.isfinite(a).all(), 'Expected finite coordinates')
    return a


def unit(v):
    a = numbers(v)
    n = np.linalg.norm(a, axis=-1, keepdims=True)
    require((n > 1e-12).all(), 'Zero tangent, collapsed edge or parallel frame axes')
    return a / n


def winding(points, outward):
    """Sign of the entire 3D boundary relative to the intended visible side of a cap."""
    p = numbers(points)
    n = unit(outward)
    require(p.ndim == 2 and p.shape[1] == 3 and len(p) >= 3 and n.shape == (3,),
            'Expected an open list of XYZ points and one outward vector')
    # Subtract a nearby origin to limit cancellation on translated, narrow polygons.
    q = p - p[0]
    extent = np.max(np.abs(q))
    require(extent > 0., 'Coincident cap points')
    q /= extent
    require((np.linalg.norm(q - np.roll(q, 1, axis=0), axis=1) > 1e-12).all(),
            'Repeated cap point or collapsed edge')
    area = np.cross(q[:-1], q[1:]).sum(axis=0)
    facing = float(np.dot(area, n))
    require(abs(facing) > 1e-12, 'Degenerate cap or edge-on outward vector')
    return 1 if facing > 0 else -1


def pitch(centre, spacing, count):
    """Equally spaced blade or clamp centres. Works for even and odd counts."""
    require(isinstance(count, int) and count > 0 and spacing > 0, 'Check repeat and pitch')
    return numbers(centre + spacing * (np.arange(count) - (count - 1) / 2))


def circle_steps(radius, sag, repeat=1):
    """Smallest multiple of repeat bounding the inscribed polygon's sagitta."""
    require(0 < sag < radius and np.isfinite(radius), 'Require 0 < sag < radius')
    require(isinstance(repeat, int) and repeat > 0, 'Invalid sector count')
    angle = 2 * np.arcsin(sqrt(sag / (2 * radius)))
    return max(1, ceil(pi / (angle * repeat))) * repeat


def revolve(points, centre, axis, count):
    """Rotate a point set about a real axle. No duplicate terminal sector."""
    p, c, k = numbers(points), numbers(centre), unit(axis)
    require(p.ndim == 2 and p.shape[1] == 3 and c.shape == k.shape == (3,), 'Expected 3D points, centre and axis')
    require(isinstance(count, int) and count > 0, 'Invalid sector count')
    q = p - c
    axial = (q @ k)[:, None] * k
    side = np.cross(k, q)
    return np.array([c + axial + cos(a) * (q - axial) + sin(a) * side
                     for a in 2 * pi * np.arange(count) / count])


class Span:
    """Bezier span with analytic first and second derivatives."""
    def __init__(self, points):
        self.p = numbers(points).copy()
        require(self.p.ndim == 2 and len(self.p) >= 2, 'Need at least two control points')
        n = len(self.p) - 1
        self.d = np.diff(self.p, axis=0) * n
        self.dd = np.diff(self.d, axis=0) * (n - 1) if n >= 2 else self.p[:1] * 0

    @staticmethod
    def at(controls, t):
        n = len(controls) - 1
        return sum(comb(n, k) * t ** k * (1 - t) ** (n - k) * p for k, p in enumerate(controls))

    def eval(self, t):
        return self.at(self.p, t), self.at(self.d, t), self.at(self.dd, t)

    def offset(self, t, distance):
        p, v, _ = self.eval(t)
        x, y = unit(v)
        return p + distance * np.array([y, -x])


def curvature(v, a):
    """Signed planar curvature per unit length."""
    x, y = unit(v)
    return (x * a[1] - y * a[0]) / np.dot(v, v)


def rounded_path(corners):
    """Join lines by quintic G2 blends. Third coordinate is tangent setback, not radius."""
    c = numbers(corners)
    require(c.ndim == 2 and c.shape[1] == 3 and len(c) >= 3 and (c[:, 2] > 0).all(),
            'Supply at least three (u, v, positive setback) corners')
    p = c[:, :2]
    sides = np.roll(p, -1, axis=0) - p
    require(np.sum(p[:, 0] * sides[:, 1] - p[:, 1] * sides[:, 0]) > 0, 'Expected CCW outline')
    v = unit(sides)
    require((np.linalg.norm(sides, axis=1) > c[:, 2] + np.roll(c[:, 2], -1)).all(),
            'Setbacks consume a straight segment')
    require((np.sum(v * np.roll(v, 1, axis=0), axis=1) > -1 + 1e-10).all(), 'Reversing corner')
    bends = []
    for i, a in enumerate(p):
        h = c[i, 2]
        s, t = h * v[i - 1], h * v[i]
        # Three controls collinear on each tangent give zero end curvature.
        bends.append(Span([a - s, a - .557 * s, a - .161 * s, a + .161 * t, a + .557 * t, a + t]))
    out = []
    for i, arc in enumerate(bends):
        out.extend([Span([bends[i - 1].p[-1], arc.p[0]]), arc])
    return out


def sample_path(spans, model, offsets, error, angle=12., *, max_depth=14):
    """Common adaptive stations for planar offsets mapped into 3D.

    model(u, v, depth) returns an XYZ triple. Depth zero is the test surface.
    Check all requested offset rails. Returns (span, t) pairs and sampled maxima.
    """
    offsets = numbers(offsets)
    require(len(spans) and offsets.ndim == 1 and offsets.size and error > 0 and
            0 < angle <= 180 and 0 <= max_depth <= 24, 'Check spans, rails and tolerances')
    coords = []
    maxerr = maxangle = 0.
    for i, span in enumerate(spans):
        def calc(t):
            p, v, a = span.eval(t)
            require((1 + curvature(v, a) * offsets > 1e-7).all(), 'Offset develops a local cusp')
            x, y = unit(v)
            return numbers([model(*(p + w * np.array([y, -x])), 0.) for w in offsets])

        def refine(a, b, start, end, depth):
            nonlocal maxerr, maxangle
            mid = (a + b) * .5
            m = calc(mid)
            t = np.array([.25, .5, .75])[:, None, None]
            exact = np.stack([calc(.75 * a + .25 * b), m, calc(.25 * a + .75 * b)])
            dist = float(np.linalg.norm(exact - (start + (end - start) * t), axis=-1).max())
            dirs = unit([span.eval(q)[1] for q in (a, mid, b)])
            turn = degrees(acos(float(np.clip((dirs @ dirs.T).min(), -1., 1.))))
            if dist > error or turn > angle:
                require(depth < max_depth, 'Sampling limit reached before tolerance')
                refine(a, mid, start, m, depth + 1)
                refine(mid, b, m, end, depth + 1)
            else:
                maxerr = max(maxerr, dist)
                maxangle = max(maxangle, turn)
                coords.append((i, a))

        refine(0., 1., calc(0.), calc(1.), 0)
    return coords, maxerr, maxangle


class Spline:
    """C2 natural cubic interpolant. Use increasing parameter values, e.g. chord lengths."""
    def __init__(self, t, values):
        t, p = numbers(t).copy(), numbers(values).copy()
        require(t.ndim == 1 and p.ndim == 2 and len(t) == len(p) >= 2,
                'Need matching parameters and rows of values')
        h = np.diff(t)
        require((h > 0).all(), 'Stations must increase')
        a = np.eye(len(t))
        b = np.zeros_like(p)
        for i in range(1, len(t) - 1):
            u, v = h[i - 1], h[i]
            a[i, i - 1:i + 2] = u, 2 * (u + v), v
            b[i] = 6 * ((p[i + 1] - p[i]) / v - (p[i] - p[i - 1]) / u)
        self.t, self.p, self.dd = t, p, np.linalg.solve(a, b)

    def eval(self, t):
        require(self.t[0] <= t <= self.t[-1], 'Station outside fitted span')
        i = min(len(self.p) - 2, bisect_right(self.t, t) - 1)
        h = self.t[i + 1] - self.t[i]
        b = (t - self.t[i]) / h
        a = 1 - b
        l, r = self.p[i:i + 2]
        u, v = self.dd[i:i + 2]
        point = a * l + b * r + ((a ** 3 - a) * u + (b ** 3 - b) * v) * h * h / 6
        tangent = (r - l) / h + ((1 - 3 * a * a) * u + (3 * b * b - 1) * v) * h / 6
        return point, tangent, a * u + b * v


def frame(tangents, outward):
    """Orthonormal (across, outward) for a sweep constrained by a surface normal."""
    t = unit(tangents)
    ref = numbers(outward)
    require(t.shape[-1] == ref.shape[-1] == 3, 'Expected XYZ axes')
    v = unit(np.cross(t, ref))
    return v, unit(np.cross(v, t))


def sweep(points, tangents, outward, section):
    """Stations x profile x 3. Section coordinates are true cross-distance and height."""
    p, t, profile = numbers(points), numbers(tangents), numbers(section)
    require(p.ndim == 2 and p.shape == t.shape and p.shape[1] == 3 and
            profile.ndim == 2 and profile.shape[1] == 2, 'Check stations and profile')
    side, up = frame(t, outward)
    require(side.shape == p.shape, 'Use one outward vector or one per station')
    return p[:, None] + side[:, None] * profile[None, :, :1] + up[:, None] * profile[None, :, 1:]


def cut_measure(a, b, na, nb):
    """Corresponding lip pairs. Width in normal sections, height step, angle in degrees."""
    a, b, na, nb = (numbers(x) for x in (a, b, na, nb))
    require(a.ndim == 2 and a.shape == b.shape == na.shape == nb.shape and
            len(a) >= 2 and a.shape[1] == 3, 'Need matched pairs and outward normals')
    na, nb = unit(na), unit(nb)
    t = unit(np.gradient((a + b) * .5, axis=0))
    delta = b - a
    direct = delta - t * np.sum(delta * t, axis=1)[:, None]
    avg = unit(na + nb)
    w = np.linalg.norm(direct, axis=1)
    step = np.abs(np.sum(avg * direct, axis=1))
    angle = np.degrees(np.arccos(np.clip(np.sum(na * nb, axis=1), -1., 1.)))
    return w, step, angle


def fit_open_cut(widths, target):
    """Estimate fractional changes to a one-level open Catmull-Clark edge with fixed corners.

    Return one scale adjustment per original station. Remeasure after applying.
    """
    w = numbers(widths)
    require(w.ndim == 1 and len(w) >= 3 and len(w) % 2 == 1 and (w > 0).all() and
            np.isfinite(target) and target > 0, 'Need positive widths, 2n-1 samples, positive target')
    n = (len(w) + 1) // 2
    eye = np.eye(n)
    basis = np.zeros((2 * n - 1, n))
    basis[0], basis[-1] = eye[0], eye[-1]
    basis[1::2] = (eye[1:] + eye[:-1]) * .5
    basis[2:-1:2] = .75 * eye[1:-1] + .125 * (eye[2:] + eye[:-2])
    return np.linalg.lstsq(basis, target / w - 1., rcond=None)[0]


def quadratic_stations(values):
    """Least squares quadratic through both endpoints of equally spaced landmark rows."""
    p = numbers(values)
    require(p.ndim == 2 and len(p) >= 3, 'Supply three or more rows of coordinates')
    t = np.linspace(0, 1, len(p))[:, None]
    baseline = (1 - t) * p[0] + t * p[-1]
    weight = t * (1 - t)
    return baseline + weight @ np.linalg.lstsq(weight, p - baseline, rcond=None)[0]


def parallel_stations(lo, hi, value, count, iterations=36):
    """Invert a continuous strictly monotone station coordinate to space parallel details."""
    require(lo < hi and isinstance(count, int) and count >= 2 and iterations > 0, 'Invalid station range')
    checks = numbers([value(t) for t in np.linspace(lo, hi, 17)])
    direction = np.sign(checks[-1] - checks[0])
    require(checks.ndim == 1 and (np.diff(checks) * direction > 0).all(), 'Choose a monotone span')
    ts = [lo]
    for v in np.linspace(checks[0], checks[-1], count)[1:-1]:
        a, b = lo, hi
        for _ in range(iterations):
            m = (a + b) / 2
            if (value(m) - v) * direction > 0:
                b = m
            else:
                a = m
        ts.append((a + b) / 2)
    return numbers(ts + [hi])


def mesh_report(mesh, limit=8):
    """Check a Blender Mesh in local space, preferably one evaluated part before join.

    A BVH overlap is a reason to inspect the two triangles. Intersecting inserts
    and disconnected shells inside a single mesh can be intentional.
    """
    from mathutils.bvhtree import BVHTree
    require(isinstance(limit, int) and limit >= 0, 'Invalid sample count')
    mesh.calc_loop_triangles()
    vs = [v.co.copy() for v in mesh.vertices]
    ts = [tuple(t.vertices) for t in mesh.loop_triangles]
    require(len(ts) > 0, 'No triangles to check')
    points = numbers(vs)[np.array(ts, dtype=int)]
    flat = np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0])
    sizes = np.linalg.norm(flat, axis=1)
    loops = np.array([tuple(t.loops) for t in mesh.loop_triangles], dtype=int)
    normals = numbers([n.vector for n in mesh.corner_normals])[loops]
    require(normals.shape == points.shape, 'Missing corner normals')
    dots = np.einsum('tni,ti->tn', normals, flat / np.maximum(sizes[:, None], 1e-30))
    opposed = np.flatnonzero(dots.max(axis=1) < -.02)
    corners = np.argwhere(dots < -.02)
    invalid = np.argwhere(np.abs(np.linalg.norm(normals, axis=2) - 1.) > .05)
    tiny = np.flatnonzero(sizes <= 0)
    tree = BVHTree.FromPolygons(vs, ts, all_triangles=True)
    intersections = [(i, j) for i, j in tree.overlap(tree)
                     if i < j and set(ts[i]).isdisjoint(ts[j])]
    return dict(triangles=len(ts), zeroArea=len(tiny), opposedFaces=len(opposed),
                opposedCorners=len(corners), invalidNormals=len(invalid),
                independentOverlaps=len(intersections),
                samples=dict(zeroArea=tiny[:limit].tolist(), opposedFaces=opposed[:limit].tolist(),
                             opposedCorners=corners[:limit].tolist(), invalidNormals=invalid[:limit].tolist(),
                             independentOverlaps=sorted(intersections)[:limit]))
