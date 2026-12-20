# Car bodywork and wheels

Use the sections that apply to the requested edit. For a repair, retain the donor's axle centres, sockets, neighbouring seams and sound surfaces. For a new design, establish those anchors before making detailed parts.

The time ranges point to examples in JOYCE 3D’s *Blender Car Modeling Tutorial From Basics to Pro Level Details (Realtime)*. The fit checks and Workshop commands below adapt the techniques to editable assets. The workflow works without the video, its drawings or extensions.

## Register the views and block out half the shell

**00:35–07:12** · Put side, top, front and rear references in separate orthographic views. Match the ground line, centre plane, axle stations and overall width. Use a known wheelbase to scale the side and plan views, then width to register the end views. Check the rear view's handedness. If views disagree, keep measured hard points fixed and record which contour is uncertain. Avoid tracing perspective distortion into the cage.

Start with a sparse centre profile from nose through cowl, roof crown and deck. Extrude rows out to the roof rail, shoulder, widest section and sill. Set heights in profile, widths in plan and the inward lean of the cabin in the end views. Leave the centre boundary open on the local mirror plane. Match the crown across it by keeping the first transverse edges close to perpendicular to the plane.

Place simple tire envelopes at the axles. Inset the arch region with the lower border open, remove the interior faces and distribute vertices along the arc. Check axle-to-lip clearance at the front, crown and rear of each opening. Add the inward wheelhouse return once the flare also reads in plan. Preserve the required steering and suspension envelope when supplied.

**Checkpoint** · Hide the drawings and orbit the unpolished shell at a low three-quarter angle. A good side trace can still have a flat roof or a waist that bulges between stations. Correct the few controlling rows before adding loops.

## Route the surface around openings

| Example in the tutorial | Modeling decision | Check before moving on |
| --- | --- | --- |
| Side glass, roof and cowl, 08:05–23:50 | Carry the beltline and pillar contours through the cage. Slide the existing vertices into the window corners, then inset the opening as a region. Derive the frame and pane boundary from that same perimeter. | Follow a highlight across the header. Check pillar thickness from the front and side. Use [vehicle glass](vehicle-glass.md) for a measured pane and gasket. |
| Deck and tail, 24:35–32:05 | Shape the recess from above, set deck height in profile and check the outside corner from behind. Continue the shoulder into the lamp ledge. | The outer silhouette should survive when the lamp insert is hidden. |
| Hood, headlamp and intake, 32:50–52:20 | Establish the hood ridge and fender peak first. Cut the opening into their edge flow, extrude its rim inward and bridge corresponding edges to form depth. Fit the divider and lower lip against the same corners. | Inspect from below and in plan for crossed faces, paper-thin lips and a divider floating outside its socket. |
| Sill, arch returns and rear lip, 53:05–62:15 | Extend the sill section into the arch, taper the returns and dissolve redundant cuts where the section becomes simple again. | Check the underside and tire clearance. Keep high-valence vertices away from the crown of the flare. |

Use separate named objects at real assembly boundaries when independent editing matters. Keep one continuous cage across uninterrupted painted curvature. Splitting a smooth sheet before subdivision creates new boundary edges that can shrink apart. Follow [panel fit and topology](panel-fit.md) to carry the slope across a cut, shape the returns and seat a door seal.

## Control highlights without rounding every edge

**1:02:30–1:06:39** · For a symmetric painted shell, try this order on the working copy.

1. **Mirror** across the local width axis. Snap seam vertices to zero on that axis, use Merge and Clipping, then check for doubled centre faces. If the seam flashes, inspect overlaps and unwelded vertices before raising the merge distance. Keep it below the smallest deliberate separation.
2. **Bevel** with Limit Method set to **Weight**. Use Select Sharp Edges to get candidates, then remove edges on broad crowns and add missed ridges by hand. Set edge bevel weights on the intended lips and creases. Start with a narrow width and few segments. Check scale and tight corners for overlap. Mark Sharp alone does not set the bevel weight.
3. **Subdivision Surface** with Catmull-Clark. Compare the cage and a low-level preview under a strip light. If the reflection pinches, slide or dissolve crowded support edges and move poles into flatter areas. If a ridge washes out, adjust its weight or local support spacing. Increase levels only when the silhouette at the target distance warrants the extra triangles.

Inspect the mirrored centre, arch crown and opening corners with [clay and reflection bands](finishes.md). The Workshop JSON `bevel` edit appends an angle-based bevel. Edit the existing weighted modifier directly for this workflow.

## Build one repeat of a wheel

**1:07:10–1:14:33** · Match tire outside diameter, rim diameter and section width separately. Form the tire and barrel as concentric rings. Round the tire shoulders in section and check the contact height before detailing the rim.

Model one spoke sector from the rim toward the hub, including half of each neighbouring void where useful. Place the sector origin and an Empty at the exact hub centre with consistent axes and unit scale. In an Array, disable constant and relative offsets, use the Empty as Object Offset and rotate it about the axle by **360° / repeat count**. Five sectors use 72° each. Count repeats of the whole motif, including the original sector.

Check the last-to-first join as closely as the first pair. A spiral suggests a scale or origin mismatch. Merge only coincident sector boundaries on a working copy, then inspect the hub, spoke roots and rim under subdivision. Keep the tire, rim and brake hardware separable as needed. Check both axles in plan for track and offset, and in profile for ground contact. Respect directional tread and asymmetric wheel designs.

## Bring the cage into Workshop

Prepare all parts for the first split. For example, include the hood, trim and static wheel copy together. Hide the procedural wheel master from both viewport and renders or keep it in another file. Excluding it from the selection alone can leave a second wheel visible. For an existing Workshop, edit the linked parts directly. Running split again cannot append parts.

Use **Parts → Objects → Keep modeling cages → Split selected meshes**, or run from the skill folder with fresh output directories. Substitute real names and paths.

```text
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 --python scripts/workshop.py -- inspect Car.blend --objects Hood Trim WheelStatic --by objects --out Inspection
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 --python scripts/workshop.py -- split Car.blend --objects Hood Trim WheelStatic --by objects --keep-cages --out Stage
```

- Each modified input must be a visible, unparented static mesh with only local Mirror, Bevel, Solidify or Subdivision Surface modifiers. The stack is copied in its existing order. Ordinary static pieces can be included alongside it. Each whole object becomes one part, including both mirrored halves.
- For an Empty-driven Array, external Mirror object or another unsupported stack, preserve the procedural master and apply the dependent modifiers on a separate static copy. For material, group, shell or island splits, evaluate the complete surface on a copy first and inspect the new face assignments.
- Compare the inspect report's base `triangles` and `bounds` with `viewport` on modified objects. Split, triangle limits and GLB use viewport evaluation. Check modifier visibility, subdivision levels and scene Simplify against the intended output. Render settings can differ.
- Reopen `Stage/Workshop.blend`, isolate a part and confirm the cage and weights are editable. Check the adjacent surfaces assembled at zero Explode. Compare the [reimported GLB](../SKILL.md#reassemble-and-verify) at the same camera, including both flanks, centre seam, headlamp pockets and wheel contacts.
