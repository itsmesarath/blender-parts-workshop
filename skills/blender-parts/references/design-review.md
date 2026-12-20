# Vehicle drawings and independent review

For a new vehicle or substantial rebuild, check proportions before detailed modeling. Use the same signed axes, units, origin, pose and protected interfaces throughout. Call out which dimensions come from an existing game asset, which come from an approved drawing, and which are design choices. A perspective sketch can define appearance without being suitable for measurement.

## Assign the five roles

When the user asks for an agent team, give each specialist the same brief, reference set, camera, scale and revision. If simultaneous slots are limited, run these roles in stages and bring the two inspectors back for the assembled result. In a single-agent session use the same order and separate review passes. Never claim independent review when one person or one agent performed all steps.

| Role | Responsibility | Hand off |
|---|---|---|
| Dimensions and sketches | Go first. Read the actual dimensions and register all sketches. Check the original and the final assembly independently. | A fixed set of landmarks, source and pose, drawings, scale intervals, tolerances, unknowns, measured differences |
| Body designer | Shape the body, arches, bumpers, intakes, wheels and exposed trim using the common sections. | Editable parts with named joints, section profiles, material IDs and mesh costs |
| Glass and frame designer | Fit the roof, apertures, windshield and side frames, glass, seals, guards and mount seats. | Shared boundaries, evaluated clearances, retained pivots and contact measurements |
| Curve and surface inspector | Audit the designers' actual combined geometry without modifying it. Find and localize imperfections. | Reproducible view, object and location, severity, measurement and repeat after correction |
| Texture and color specialist | Develop the finish in parallel from the approved palette and material IDs, then verify it on the assembled model. | Material sources, physical roles, close and distant captures, artwork registration, export and renderer checks |

For a different vehicle type, divide the parts at real interfaces. Give each editable file and seam one owner. Designers share one master section or construction curve at every join. Send measurement findings back to the owner. The lead combines the parts, keeps the original recoverable and supplies both inspectors the same final revision. After any late change repeat the affected fit, appearance and export checks.

## Check the sketches before making parts

1. **Establish constraints.** Record the real axle centres, left and right tracks, rolling radii, ground plane, body extremes, roof and belt heights, glass endpoints, overhangs, attachment frames, pivots, clearance zones and effect origins. Separate the body, mirrors, tires and deployed attachments when measuring bounds. For a blank design start from a dimensioned box-and-wheel model. Preserve known asymmetric details.
2. **Register each view.** Use level, square-pixel, side, top, front and rear orthographic views. Mark wheel centres and road contacts, check the nose direction and reverse the correct axis at the rear. Track visible points separately from hidden construction guides. For perspective art match the camera and check held-out landmarks visually. Never derive true widths from a foreshortened wheel ellipse. Keep stowed and deployed drawings separate.
3. **Test independent distances.** Scale the side from the wheelbase and the ends from width or track. Check overhangs, roof, arch and glass stations independently. In plan, cross-check both width and length. Record reading errors before fitting, including line thickness and occlusion. For a positive length L wider than its uncertainty v, a reading P with endpoint uncertainties u gives a scale interval from (P−2u)/(L+v) to (P+2u)/(L−v). Disjoint intervals cannot describe one uniform scale. Do not stretch axes independently or raise the allowances to pass.
4. **Repair conflicts at the source.** Keep incompatible panels as style references. Reproject the measured donor or approved coarse model in Blender to produce registered replacements. Use the same axes and ground plane with explicit pixels/mm and unclipped margins. Record the camera transformation and the hash of each plate. Check measured pixels against the world bounds, axle guides and independent sections. When some views are unavailable, proceed from resolved constraints, flag inferred contours and leave those views unverified.
5. **Lock the design.** Inspect the projections side by side for continuous feature lines, trim and seam placement, openings, handed parts, pose and silhouette. Render a three-quarter view as a further visual check. Keep these records with the revision. Recheck at blockout, after modifiers and after export using the same fixed coordinates. Preserve the user's approval step for a sample before repeating it across a fleet.

## Run the drawing check

Use [drawing_check.py](../scripts/drawing_check.py) with standard Python. Default required views are `side`, `plan`, `front` and `rear`. For a focused part check, explicitly list the intended subset in `required`. This small example tests one level side drawing.

```json
{
  "pose": "road",
  "required": ["side"],
  "tolerance_mm": 0.1,
  "points_mm": {
    "front": [1100, 770, 300],
    "rear": [-1500, 770, 300],
    "contact": [1100, 770, 0],
    "roof": [0, 0, 1200]
  },
  "views": {
    "side": {
      "kind": "orthographic",
      "axes": ["-X", "-Z"],
      "reading_px": 0.5,
      "marks": {"front": [450, 450], "rear": [1750, 450], "contact": [450, 600], "roof": [1000, 0, 1]}
    },
    "hero": {"kind": "perspective"}
  }
}
```

```text
python scripts/drawing_check.py Marks.json --out Registration.json
```

- Give each mark as [pixel right, pixel down] from the upper left, with optional third value replacing the pixel reading uncertainty for that mark. Enter `null` for one unreadable coordinate. A point has a three-coordinate world location in mm. Each measured axis uses the specified per-coordinate tolerance. Keep a single source per drawing. The helper uses marked points and does not infer a 3D model from image pixels.
- With X forward, Y left, Z up and the nose on the left in side and plan, use side [−X,−Z], plan [−X,+Y], front [+Y,−Z] and rear [−Y,−Z]. Use ASCII signs in JSON. Translate and scale each drawing independently. Check the same landmarks and allowances against all of them.
- The helper intersects the allowed scale ranges for all pairs along both axes. It solves the two origin coordinates at a compatible scale and reports signed residuals. Look at the limiting pairs if a drawing fails. Exit 0 means the supplied measurements are mutually consistent. Exit 1 requests review. Exit 2 indicates invalid data or an output path error. A new output file is required. Inspect small spans, large tolerances and missing features separately. A sparse passing set cannot establish a full silhouette.
- To check an assembly, add `measured_mm` with the evaluated XYZ for each locked point in `points_mm`, and `limit_mm` as a maximum 3D distance or a dictionary of per-point limits. Use the same world frame and pose. A missing measurement or excessive movement fails the check. For a fixed section profile, call `drawing_check.compare_points(locked, measured, limits)` with a separate set of named samples. Store signed deltas and total displacement. The section sample names should refer to a specific physical plane and feature, so a topology change does not change correspondence.
- Never register the finished vehicle to itself to claim shape fidelity. Compare section widths, heights, symmetry and tire contact at fixed stations against the locked profile. Inspect a transparent overlap of the two projections or slide between them. Compare contact locations and transforms on evaluated meshes, in addition to the drawing numbers. Quantify any designed departures. Mark untested motion ranges.

## Check curves and finish independently

Inspect clay, strip and zebra views using [precision geometry](precision.md). Follow both sides of each visible radius. Look behind grilles and trims, along long highlights and at the ends of small parts. Check rail widths, tangent and curvature changes, smooth corner normals, closure, visible daylight and the actual depth ordering of adjacent surfaces. A clean topology report can still hide a sheet of paint that breaks through a grille. Check backface culling, the underside, both wheel directions and the fixed view in the target renderer.

Give the finish specialist a primary pigment, structural neutral, accent and protected surfaces. Use [finishes and proofs](finishes.md). Match camera, lights, exposure and pose when comparing paint in neutral light and in the target scene. Compare midtones, shadow detail, bright edges and clipped highlights separately. Check roughness, metalness, normal-map conventions, UVs and packed IDs after export at target precision. Verify lettering and tread directions, decal clearance from handles and intakes, wear restricted to contact points, and the clean finish with graphics disabled. Inspect all offered liveries on both sides, close up and at intended distance. Check motion, shimmer, shader cost and device performance where available. Send geometric defects to the designers. Distinguish renderer preview from hardware verification.

## Verify the assembled vehicle in the garage

1. **Record each real camera.** Include the player’s normal framing, both low front corners, a rear three-quarter and a high view. Record the optical center and camera rotation in the vehicle frame, horizontal or vertical field of view, viewport dimensions, crop, pose, wheel steering and cover positions. Keep the same settings for the original, the rebuild, each finish and the restored original. Compare the logged values after the camera settles. Aim targets and nominal distances alone can miss a change in framing.
2. **Trace visible openings.** If the renderer supports it, compare a front-face depth pass with a two-sided pass of the evaluated triangles from those cameras. Otherwise cast rays from the calibrated cameras with the same culling rules. Flag connected patches that see only a backface or see daylight through a join. Record the pixel bounds, face names and hit locations. Check suspicious patches again at fractional pixel offsets. Inspect actual frame captures as well. A grazing silhouette, grille vent, stowed hinge clearance or transparent pane can be legitimate.
3. **Repair the responsible part.** Fit a return, flange or recessed liner to the shared boundary. Keep vents open and glass clear. Assign accent material to a real bevel where possible. Retain the specified panel gap and wheel clearance. Recheck both sides at the original angles and inspect a neighboring angle for a new overlap. Leave documented donor details intact when the brief protects them.
4. **Prove the handoff.** Reopen the editable file and the exported meshes. Check oriented triangles, smooth corner normals, pivot positions, material sections, clearance, visible seams and the complete triangle count including retained parts. Restore the original and compare with its first frame, allowing for measured temporal variation. Record which checks used a static pose, a mobile renderer preview or physical hardware. Keep untested motion ranges explicit.
