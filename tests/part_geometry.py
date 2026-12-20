"""Offline checks for precision profiles, pitch, frames and projected gap measurements."""
import json
from pathlib import Path
import sys
import math
import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/blender-parts/scripts'))
import part_math as pm
import workshop as w


def rejects(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError('Expected invalid geometry to be rejected')


out = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
out.mkdir(parents=True, exist_ok=False)
bpy.ops.wm.read_factory_settings(use_empty=True)
corners = [(-211, 165, 14), (211, 165, 14), (313, 496, 17), (271, 536, 15),
           (-271, 536, 15), (-313, 496, 17)]
path = pm.rounded_path(corners)
for i, curve in enumerate(path):
    a, s, u = path[i - 1].eval(1)
    b, t, v = curve.eval(0)
    assert np.linalg.norm(b - a) < 1e-10
    assert np.linalg.norm(pm.unit(s) - pm.unit(t)) < 1e-10
    assert abs(pm.curvature(s, u) - pm.curvature(t, v)) < 1e-10
rejects(lambda: pm.rounded_path(corners[::-1]))
rejects(lambda: pm.rounded_path([(0, 0, 1), (2, 0, 1), (1, 1, 1)]))


def front(y, z, depth):
    return depth - .00036 * y * y, y, z


flat, _, _ = pm.sample_path(path, lambda y, z, d: (d, y, z), [0, 31], .24, 10)
assert len(flat) * 6 * 2 == 936
ids, sag, turn = pm.sample_path(path, front, [0, 31], .24, 10)
assert len(ids)*6*2 == 1224 and sag <= .24 and turn <= 10
rejects(lambda: pm.sample_path(path, front, [-200], .2))
rejects(lambda: pm.sample_path(path, front, [0], .001, max_depth=0))
rings = []
for k, t in ids:
    curve = path[k]
    inner, outer = curve.offset(t, 0), curve.offset(t, 31)
    assert abs(np.linalg.norm(inner - outer) - 31) < 1e-10
    rings.append([front(*curve.offset(t, distance), depth) for distance, depth in
                  [(0, -20), (31, -20), (31, 0), (28, 3), (3, 3), (0, 0)]])
a, b = len(rings), len(rings[0])
pts = np.array(rings).reshape(-1, 3) * .001
faces = [(i*b+j, ((i+1) % a)*b+j, ((i+1) % a)*b+(j+1) % b, i*b+(j+1) % b)
         for i in range(a) for j in range(b)]
mesh = bpy.data.meshes.new('Joined surround')
mesh.from_pydata(pts, [], faces)
mesh.update()
assert not mesh.validate(verbose=False)
assert w.snap(mesh) == 2*a*b and min(t.area for t in mesh.loop_triangles) > w.MIN_TRIANGLE_AREA
report = pm.mesh_report(mesh)
assert not any(report[k] for k in ('zeroArea', 'opposedFaces', 'invalidNormals', 'independentOverlaps'))
crossed = bpy.data.meshes.new('Deliberate intersection')
crossed.from_pydata([(-1, -1, 0), (1, -1, 0), (0, 1, 0), (0, 0, -1), (0, 0, 1), (.5, .5, .2)],
                    [], [(0, 1, 2), (3, 4, 5)])
crossed.update()
crossing = pm.mesh_report(crossed)
assert crossing['independentOverlaps'] == 1
assert crossing['samples']['independentOverlaps'] == [(0, 1)]
bpy.data.meshes.remove(crossed)
obj = bpy.data.objects.new(mesh.name, mesh)
bpy.context.scene.collection.objects.link(obj)
assert np.allclose(pm.pitch(0, 35, 4), [-52.5, -17.5, 17.5, 52.5])
assert np.allclose(pm.pitch(0, 35, 3), [-35, 0, 35])
n = pm.circle_steps(312., .25, 14)
assert n % 14 == 0 and 312 * (1 - math.cos(math.pi / n)) <= .25
rejects(lambda: pm.circle_steps(1, 0))
c = [87, 11, -9]
pieces = pm.revolve([[87, 11, 211]], c, [0, 10, 0], 14)
assert np.allclose(np.linalg.norm(pieces[:, 0] - c, axis=1), 220.)
assert np.ptp(np.linalg.norm(pieces[:, 0] - np.roll(pieces[:, 0], 1, axis=0), axis=1)) < 1e-10

values = [[0, 10], [4, 18], [8, 24], [12, 31]]
fitted = pm.quadratic_stations(values)
assert np.allclose(fitted[[0, -1]], [values[0], values[-1]])
assert np.allclose(np.diff(fitted, n=3, axis=0), 0)
guide = pm.Spline([0, 1, 3, 5], values)
assert np.allclose(guide.eval(1)[0], values[1])
for k in (1, 3):
    left, right = guide.eval(k - 1e-7), guide.eval(k + 1e-7)
    for u, v in zip(left, right):
        assert np.linalg.norm(u-v) < .00001
rejects(lambda: pm.Spline([0, 1, 1, 2], values))
ts = pm.parallel_stations(0, 1, lambda t: 4 - t*t, 5)
assert np.allclose(4-ts*ts, np.linspace(4, 3, 5))
rejects(lambda: pm.parallel_stations(0, 1, lambda t: (t-.5)**2, 5))
p, t = [], []
for x in np.linspace(0, 5, 31):
    q, d, _ = guide.eval(x)
    p.append([x, *q])
    t.append([1, *d])
rails = pm.sweep(p, t, [0, 0, 1], [[-7, 0], [7, 0], [7, 3]])
assert np.allclose(np.linalg.norm(rails[:, 1] - rails[:, 0], axis=1), 14.)
assert np.allclose(np.linalg.norm(rails[:, 1] - rails[:, 2], axis=1), 3.)
rejects(lambda: pm.frame([1, 0, 0], [1, 0, 0]))
# Both straight legs begin with collinear stations. A first-triangle check has no sign.
cap = np.array([[-3, 0, -2], [-3, 0, -1], [-3, 0, 0], [0, 0, 3], [3, 0, 0], [3, 0, -2]])
for offset in (0., 1e6):
    for sign in (-1, 1):
        outside = [0, sign, 0]
        order = pm.winding(cap + offset, outside)
        assert order == sign
        assert pm.winding(cap[::-1] + offset, outside) == -order
        assert pm.winding(cap[::order] + offset, outside) == 1
# A concave notch must not dictate the direction of the whole loop.
concave = [[0, 0, 0], [1, 1, 0], [2, 0, 0], [2, 4, 0], [0, 4, 0]]
assert pm.winding(concave, [0, 0, 1]) == 1
rejects(lambda: pm.winding(cap[:3], [0, 1, 0]))
rejects(lambda: pm.winding(cap, [1, 0, 0]))
rejects(lambda: pm.winding(np.vstack((cap, cap[0])), [0, 1, 0]))
rejects(lambda: pm.winding(cap, [0, 0, 0]))
normals = np.array([[0, 0, 1]] * 5)
a = np.column_stack((np.arange(5), np.zeros((5, 2))))
gaps, steps, angles = pm.cut_measure(a, a+[8, 4, .1], normals, normals)
assert np.allclose(gaps, math.hypot(4, .1)) and np.allclose(steps, .1) and np.allclose(angles, 0.)
assert np.allclose(pm.fit_open_cut([5.] * 5, 4.), -.2)
rejects(lambda: pm.fit_open_cut([4] * 4, 3))
rejects(lambda: pm.cut_measure(a, a, normals, -normals))
assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(out / 'Surround.blend'))
result = dict(stations=len(ids), sampled_sag_mm=sag, max_turn_degrees=turn,
              triangles=w.snap(mesh), circle_steps=n, sectors=len(pieces))
(out / 'Checks.json').write_text(json.dumps(result, indent=2))
print('Part geometry checks passed', result)
