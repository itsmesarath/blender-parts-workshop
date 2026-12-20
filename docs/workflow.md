# How we build models with Codex subagents

[Back to Blender Parts Workshop](../README.md) · [Install the skill](../README.md#install-the-skill) · [Rebuild the example](../README.md#rebuild-kestrel-09)

The easiest way to see how we divide a car is to look at the windshield. The body designer needs the roof opening. The glass designer needs the same opening to fit the pane and seal. If each traces it from a different picture, both pieces can look right in isolation and still leave a gap. We give one person or agent ownership of the opening profile and have both designers build from that revision.

![Kestrel 09 with the glass, wheels, body panels and wing separated for inspection](exploded.jpg)

## Run the team

Start with the [copyable prompt](../README.md#start-with-the-team-workflow). The lead keeps the original safe, writes one brief and owns the assembled Blender file. Ask for subagents explicitly in Codex. The Blender scripts handle geometry and checks. They don't start agents.

**Give everyone the same starting point.** Include the source revision, reference images, units, signed axes, ground plane, fixed landmarks, permitted changes, camera and delivery budget. Mark uncertain dimensions. For a new design, start with a box and wheels at the agreed dimensions. For a repair, measure the donor before moving anything.

### 1. Check the references first

The **dimensions and sketches** specialist goes first and returns for the final comparison.

> Check the drawings against the wheelbase, track and ground contacts. Mark the points used to fit each view and reserve other points to test the fit. Return the scale, signed axes, protected landmarks, tolerances and conflicts. Keep perspective art for shape and camera matching.

Use the [drawing check and example JSON](../skills/blender-parts/references/design-review.md#run-the-drawing-check) for orthographic views. When a drawing needs different horizontal and vertical scales, keep the measured constraints and record the conflict. The lead shares the agreed landmarks and camera before detailed modeling starts.

### 2. Build in separate files

These assignments can run in parallel once the shared boundaries and material names are agreed. With fewer agent slots, run them in stages. Give each editable part and each shared curve one owner. Only the lead writes the combined `Workshop.blend`.

| Specialist | Assignment to give the subagent | What the lead gets back |
| --- | --- | --- |
| [Body and wheels](../skills/blender-parts/references/car-bodywork.md) | Build the shell around the fixed axles. Share the opening perimeter before adding returns. Check the arches, seams and underside. | Named parts, construction profiles, mounting points and triangle counts. |
| [Glass and frames](../skills/blender-parts/references/vehicle-glass.md) | Fit the pane, gasket and reveal from the shared perimeter. Check both ends of each seal and the reflected strip across the glass. | Editable glazing and trim, section measurements and any unresolved clearances. |
| [Texture and color](../skills/blender-parts/references/finishes.md) | Develop the finish against the agreed material IDs. Compare plain paint and graphics from both sides at close range and at the delivery distance. | Material recipes, source maps, UV checks and matching comparison views. |

If a shared opening changes, send the new profile to both designers and repeat the fit check. A finish specialist who sees a broken reflection should send the camera and part name back to the geometry owner.

### 3. Assemble one revision

The lead brings the parts together in a fresh file. Use **Objects → Keep modeling cages** for complete objects with supported modifiers. Use **Groups** for a static mesh with named face ownership. [Inspect before splitting](../skills/blender-parts/SKILL.md#set-up-the-graph) and resolve ambiguous faces. For an existing Workshop, edit the linked designs directly.

Use **Check fit** to see neighbours in wireframe. Use **Explode** to expose hidden joints, then reset it to zero. Save a numbered revision and send the same file, camera and original brief to both reviewers.

### 4. Review, repair and repeat

**Curve and surface inspector** works read-only on the combined model.

> Follow a strip reflection over the hood, glass, shoulder and rear arch. Check the grille from below, wheelhouses from both sides and trim with backface culling on. For each issue, return the part, camera, exact location, evidence and a way to repeat the check. Leave the geometry unchanged.

The **dimensions reviewer** measures the protected points again on the assembled model and the reimport. The **finish specialist** checks the actual exported materials. The lead routes each defect to its owner, rebuilds and repeats the failed view plus a neighbouring angle. Keep the same lens, pose, exposure and lighting across revisions.

For a solo session, do the same passes in sequence and identify them as self-review. For a small edit such as changing a caliper finish, use only the relevant checks.

## The grille gap

On one vehicle rebuild, a low view revealed daylight behind the grille. The normal garage shots looked clean. The inspector traced the opening to the lower edge of the grille and recorded a repeatable sightline. The fix was a short folded return on that part.

| Same static check | Before | After |
| --- | ---: | ---: |
| Open edges on the grille foot | 28 | 0 |
| Rays passing through the unintended gap | 1,158 | 0 |
| Triangles in the grille foot | 96 | 122 |

The lead reopened the export and checked that the surrounding parts stayed in place. The repair cost 26 triangles. It also kept the intended intake open. These measurements came from that vehicle's static review. The [topology report](../skills/blender-parts/references/panel-fit.md#read-the-topology-report) counts boundary edges. Reproducing the visibility test requires the original camera and a separate depth or ray check.

## Follow the work in this repository

**Kestrel 09** is the reproducible example. In [kestrel.py](../examples/kestrel.py), search for `axles` to see how the arch openings, wheels and brakes share their positions. Search for `screen(x,v)` to see how the canopy and window trim share a surface. The builder assigns the faces to 27 groups. [wrap.py](../examples/wrap.py) adds the artwork, and [edits.json](../examples/edits.json) widens the rear wing by 12% along local Y while leaving the supports separate.

Run the [classic build](../README.md#rebuild-kestrel-09), then [compare the Viridian revision](../README.md#finish-and-compare-kestrel-09). The [build script](../examples/build.py) checks the editable part count, reimported triangle count, bounds, UV layer and mapped materials. Inspect the windshield highlight and lettering in the rendered comparison yourself.

**Jackal 09** shows the smaller repair workflow. [Watch the sidebar walkthrough](https://github.com/itsmesarath/blender-parts-workshop/releases/download/v1.1.0/Jackal-Workshop.mp4) to see how we isolated one of 45 parts, checked the engine covers against their neighbours and tried a new finish while keeping the calipers red. The original design remains available for comparison.

## Hand off the result

Keep the editable `Workshop.blend`, static `Assembled.glb`, inspection and reimport reports, and matched views together. Record the revision, intended differences and any unresolved findings. Distinguish Blender checks from tests actually run in the target renderer, on hardware or through a range of motion.
