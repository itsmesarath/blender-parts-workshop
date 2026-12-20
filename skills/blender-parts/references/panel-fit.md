# Panel fit and topology

Use this when adjacent parts should read as one flowing surface across a real gap. A raised blade, recessed vent or intentional step can have a different slope. Identify that design intent from the reference before smoothing anything.

## Lay out the defining lines

For a new patch, mark the crown, crease, recessed valley and intended cut on a photo. A silhouette drawing can hide a line below the adjacent surface. Use several angles to locate it, keeping known dimensions and mounting points fixed. Treat depth inferred from a single photo as adjustable.

Build sparse edge chains through those landmarks. Check height in profile, width in plan and the section in an end view. Pair corresponding corners and changes of curvature first. Match the number of segments **between each pair of landmarks** before bridging. Equal total counts can still produce a twist. Add a vertex where the arc tightens or dissolve one on a straight run. Inspect the smoothed result as soon as the first strips are filled.

At a crowded rear haunch, turn surplus loops down toward the flatter lower quarter instead of carrying every arch segment across the crown. Ease out a support loop or taper a local subdivision crease before it dents the next panel. Check the result under a moving highlight. A well-placed triangle on a flat return may be preferable to another loop across the shoulder.

## Continue the slope and cut the gap

1. **Keep the good side fixed.** For example, when a hood already fits, duplicate its fender-side boundary and the next inboard row as temporary guides. On sections perpendicular to the seam, extend the slope between the two rows across the intended gap. Place the new fender edge and its first supporting row along that continuation. A constant world-axis offset can make the edge look right from above while introducing a step.
2. **Test continuity.** Bridge the facing edges on a disposable joined copy, checking that corresponding landmarks connect. Look along the surface under a glossy MatCap with cavity off. A stripe that changes direction at the bridge points to a slope mismatch. A stripe that suddenly narrows or swells suggests a curvature change. Adjust the new side, discard the bridge and verify the actual pair under [strip and zebra lighting](finishes.md). The bridge itself can affect subdivision.
3. **For a continuous starting sheet**, shape the surface through the future seam first. On a working copy, straddle a long cut with two matched edge runs, or bevel the intended seam into a narrow single-segment strip along a bend. Remove just the strip faces. Separate at the real part boundary and support both edges. Keep the editable pre-cut version.
4. **Measure after smoothing.** In cross sections normal to the seam, compare the distance between the outer lip edges and the height step at both ends, midspan and tight turns. Record the observed range in scene units against the requested gap or a measured neighbouring seam. Bevel settings alone cannot predict finished width. Check the gap again with the returns in place, at zero Explode and under the delivery camera.

If a reflection still breaks, check face orientation, duplicate skins and split normals first. Then inspect section positions, support spacing and edge flow. Correct the earliest cause and compare under the same lighting.

## Finish the rim and door opening

- **Choose the section for the shot.** When only the turned edge is visible, Solidify with Fill Rim and Only Rim can retain the outer sheet and add an open return. Use a full inner wall when the reverse side is visible or a closed shell is required. For a deep asymmetric gutter, extrude a separate shaped return. Derive depth from the measured section and check object scale.
- **Preserve the outside.** Check outward normals and offset the thickness inward. For a continuous mirrored panel, merge the centre with Mirror before Solidify so the modifier sees no open edge there. Check the actual section for a centre wall, crossed corners, thin slivers and interference with the next panel. With subdivision, compare the outside profile before and after the rim. Use local supports where rounding pulls the lip away.
- **Build the jamb from the opening.** When the door reveal is in scope, use an open-door reference. Copy the door, fender and sill edge strips into separate working geometry. Shape the stepped sill and inner wall from these copies. Reserve the latch pocket and the seal channel. Derive a rounded seal from the channel edge and fit it last. Keep the exterior control vertices fixed.
- **Check both states on a copy.** With the door closed, inspect for a proud seal, paint penetration, trim against seat bolsters and light leaks from below. With the door removed or open, inspect the inner corners, latch clearance and backs of the returns. Check motion only with a known pivot or mechanism. A static fit check cannot verify a hinge sweep.
- **Check finish assignments.** A Solidify rim can use a material slot with no base faces. Inspect the evaluated materials before changing it. Generated wall UVs can collapse to a line. If a map needs area there, author a usable unwrap on a separate delivery copy or use an appropriate constant finish when artwork is unnecessary.

## Read the topology report

From the skill folder, run this on a saved assembly to inspect the linked designs. For a raw file, substitute its path and optionally add `--objects Hood Fender` with actual object names.

```text
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 --python scripts/workshop.py -- inspect Workshop.blend --topology --out PanelReview
```

In `PanelReview/Review.json`, compare each object's `topology` with `viewport.topology` when modifiers are present. The optional `samples` entries give up to eight zero-based element indices per category. Viewport indices belong to the evaluated mesh and can change with modifier settings. Locate them on a matching evaluated copy.

| Report field | How to use it |
| --- | --- |
| `triangleFaces`, `quadFaces`, `ngonFaces` | Actual polygons. The separate `triangles` total counts the triangulated result. Inspect unusual faces under subdivision on highlight paths. |
| `interiorPoles` | Interior manifold vertices with other than four incident edges. Useful on a quad cage. Expect many on a triangulated export. |
| `boundaryEdges` | One incident face. Expected on an open sheet, an Only Rim return or a seam-split import. Investigate unexpected boundaries on a closed panel. |
| `wireEdges`, `looseVertices` | Edges without faces and vertices without edges. Keep construction guides separate from delivery geometry. |
| `multiFaceEdges`, `windingConflicts` | More than two incident faces, or two faces traversing their shared edge in the same direction. Inspect duplicate walls and face orientation before welding. |

These counts describe connectivity without welding. They cannot establish gap width, detect every intersection, identify an entirely inside-out shell or certify reflection quality.
