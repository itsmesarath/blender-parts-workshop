# Dimensioned curves, frames and repeats

Start from the reference, pivots, centre planes and contact surfaces. Mark which features are ruled, circular, repeated, mirrored, deliberately creased or freeform. Preserve intentional asymmetry. Create an editable construction profile and an evaluated copy for measurement. Save the input dimensions, final measurements and inspection camera alongside the model.

Use [part_math.py](../scripts/part_math.py) from a Blender Python script. It uses NumPy and has no scene or file side effects. Add the absolute skill scripts folder to `sys.path`, then `import part_math as pm`. Use one length unit throughout the calculations. Convert millimetres to Blender metres once at mesh creation. Choose tolerances from the closest intended shot and the delivery budget.

## Choose a construction

| Part | Geometry | Check on the assembled result |
|---|---|---|
| Bonnet, fender, door, hull, fairing | Build a shared section loft. Cut across the local tangent plane. Retain the common guide and support rows. | Normal-section width, height step, slope mismatch and silhouette after modifiers |
| Windscreen, glass frame, bezels, seals | Derive the glass, gasket and reveal from one measured perimeter and its local surface normals. Sweep a constant section where the reference permits. | Outer and inner contact, corner distortion, header clearance, unbroken reflected strips |
| Roof rail, guard, mirror bezel, arch, sill, pipe | Use a circle, ellipse or spline in physical coordinates. Project the surface normal perpendicular to the tangent for the cross section. | Section width in the local frame, roll, inside radius, joint overlap |
| Grille, intake, bumper, lamp, duct | Use common corner landmarks, real lines and tangent fillets or curvature-continuous blends. Offset each rail from the same boundary. | Width, setback, tangent and curvature jumps, return depth, wall crossings |
| Slats, fins, window bars, fasteners, planks | Repeat along a measured axis, arc length or physical height. Trim each member against its opening. | Centre pitch, edge clearance, tip seating, symmetry and intended taper |
| Rims, tyres, rotors, hubs, turbine blades | Revolve a profile around the actual axle. Build one blade, then repeat by the exact angular step. | Roundness, runout, first-to-last closure, wheel-to-liner clearance, handedness |
| Wings, brackets, mounts, weapon housings | Use a common datum, matched foil sections, coaxial bores and deliberate edge breaks. Keep moving interfaces in their original local space. | Root contact, clearance in available poses, absence of exposed backs |
| Paint, trim graphics, stamped marks | Derive masks, stripe edges and spacing from the same sections or a measured UV chart. | Registration on both sides, mirrored text, mip behaviour, seam continuity |
| Bridges, buildings, ships, modular props | Use a centreline, projected sections and repeat stations for spans, rails, glazing, decks or frames. | True dimensions, corners, shared ends, contact to terrain and mating modules |

## Lines, bends and machining width

Use exact circles for a specified radius. A line meets a circular arc tangentially when the radius at contact is perpendicular to the line. Curvature still changes from zero to the reciprocal radius. For a flowing reflection, `pm.rounded_path` uses quintic Bézier transitions with collinear end controls so curvature returns to zero at each straight. The third input is the distance from a sharp corner to the tangent point on each side.

Example for a planar aperture in the YZ plane, sized in millimetres. Replace the dimensions and projection for the part being built.

```python
import numpy as np
import part_math as pm

corners = [(-211, 165, 14), (211, 165, 14), (313, 496, 17),
           (271, 536, 15), (-271, 536, 15), (-313, 496, 17)]
path = pm.rounded_path(corners)  # CCW, no duplicate last corner
def plane(y, z, depth):
    return depth, y, z

section = [(0, -20), (31, -20), (31, 0), (28, 3), (3, 3), (0, 0)]
stations, sag, turn = pm.sample_path(path, plane, [0, 31], .24, 10)
rings = np.array([[plane(*path[i].offset(t, w), d) for w, d in section]
                  for i, t in stations])
a, b = rings.shape[:2]
vertices = rings.reshape(-1, 3) * .001
faces = [(i*b+j, ((i+1) % a)*b+j, ((i+1) % a)*b+(j+1) % b, i*b+(j+1) % b)
         for i in range(a) for j in range(b)]
```

This plane produces 78 stations and 936 triangles. Mapping the same profile to `depth - .00036 * y * y, y, z` used 102 stations and 1,224 triangles in the Blender test. A curved mapping changes the 3D width and station count. Check the mapped rails. Use `pm.frame` or `pm.sweep` in 3D when true section width matters. Keep all profile rows on the same station list. Sharp breaks need their own face normals. Preserve analytic or derivative normals across smooth spans even when adjacent polygons have very different lengths.

`pm.sample_path` tests the selected offset rails at quarter, midpoint and three-quarter samples on each accepted chord at depth zero. It checks tangent turn in the source plane and rejects sampled local offset cusps. Record these as sampled errors. Also check non-local intersections, deeper returns, high-frequency detail and the evaluated mesh. A short chord alone cannot guarantee highlight quality.

## Glass and long sweeps

Start with [vehicle glass](vehicle-glass.md). For an evenly spaced profile, `pm.quadratic_stations(rows)` gives a smooth trial fit through the two end rows. Compare each component against its measured landmark. Retain intermediate constraints when the quadratic loses the reference shape. For a rail through measured landmarks use `pm.Spline(parameters, xyz_rows)`. Its natural cubic has continuous first and second derivatives with zero endpoint second derivatives. Check for overshoot and for undesired flattening at the ends. Use a separate span at a deliberate crease.

```python
points = np.array([[0, 0, 0], [40, 4, 17], [90, 6, 21], [130, 9, 15]])
t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
curve = pm.Spline(t, points)
p, tangent, _ = zip(*(curve.eval(s) for s in np.linspace(t[0], t[-1], 40)))
rails = pm.sweep(p, tangent, [0, 0, 1], [(-7, 0), (7, 0), (7, -3), (-7, -3)])
```

Use a measured outward vector per station on a changing surface. Check adjacent frames for flips. A parallel or zero outward vector has no unique projection. Use the previous valid frame projected onto the next normal plane or supply an additional reference direction. A closed rail needs matching seam position, tangent, roll and section. With angled glass, derive guard ends from intersections with the edge, including the space occupied by seals. Insert bar-edge and bevel-row intersections into the shared frame stations before meshing. Trim the entire end against the evaluated rail. A correct centre point can still leave both corners exposed. For a clamp-supported bar with a deliberate free tip, check each clamp seat and measure tip clearance separately.

## Pitch, circles and fit

- Use `pm.pitch(centre, spacing, count)` for a linear array. Use `pm.parallel_stations(lo, hi, value, count)` when the parameter runs unevenly. The function inverts a continuous, strictly monotone coordinate, such as height along a pillar. Include both endpoints. For equal path length use cumulative distances on a sufficiently sampled curve as that coordinate.
- For a circular rim use `pm.circle_steps(radius, allowed_sag, repeat)` to bound the chord error on the largest radius. Use `pm.revolve(points, centre, axis, count)` for coordinates or as an independent check of a Blender Array. The result omits the duplicate sector at 360 degrees. Keep the procedural master separate from the evaluated delivery wheel.
- Follow [panel fit](panel-fit.md). Pass paired, equally ordered outer edges and outward normals into `width, step, angle = pm.cut_measure(a, b, na, nb)`. Samples must correspond at both ends and turns. Width is the projected distance perpendicular to the local mean seam tangent. Step is the component along the average normal. Angles are in degrees. A positive width alone cannot detect crossed edges. Check point order, orientation and interference separately.
- For an open cut with one Catmull-Clark level, preserved corners, ordinary smooth boundary edges and 2n−1 matched samples, `pm.fit_open_cut(width, target)` estimates one fractional change per original control pair. With both sides editable, multiply the separation by one plus this change around a fixed midpoint. If one side is locked move only the other. Place supports along the shared crossfall. Remeasure after smoothing and after the return. Reject a collapsed or reversed step and restore the last sound copy if the error grows. Different modifier stacks need their own evaluated response.

## Inspect the evaluated mesh

For a planar cap, orient the **whole loop** toward its visible side with `order = pm.winding(points, outward)` and use `points[::order]` before creating the face. Reverse any per-corner attributes in the same order. Supply XYZ points without a duplicate endpoint. Three points along a straight leg can be collinear, and three beside a concave notch can point the wrong way. The area sum handles both. It does not check polygon simplicity. Inspect every triangle of the evaluated cap against the intended direction, then repeat after export. Check the inside of the wheelhouse from both sides with backface culling on. Also check the material’s submerged inner faces through the openings.

For a single Blender mesh, call `pm.mesh_report(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)` after a view-layer update. Check a single curved part before joining it to neighbouring inserts. Compare the base, evaluated and reimported copies. The report samples zero-based loop-triangle indices. Corner entries are pairs of triangle index and corner index within that triangle. Overlap entries are pairs of triangles with no shared vertex. Use `mesh.loop_triangles[index].polygon_index` on the same evaluation to locate a suspect face.

A deep return around a small corner can fold through itself while the edge connectivity remains valid. Check opposed shading normals against face winding and open the inside of a tight radius for inspection. Fix the profile or its thickness before changing shading. Designed overlaps, contact at split seams and intentional custom normals can appear in the report. The test skips neighbours sharing a vertex and cannot certify a watertight volume, catch every coplanar overlap or infer outward direction for an entire inverted shell.

Finish under clay, moving strips, zebra and the closest delivery camera. Inspect both sides with backface culling, then reimport the actual export. Report measured deviations and any motion, texture or device checks still untested. Keep the project’s own geometry budget and visual decisions separate from these examples.
