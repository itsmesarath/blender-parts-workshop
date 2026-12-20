---
name: blender-parts
description: Model and refine car bodywork and mechanical parts from checked sketches and reference views with dimensioned curves, swept profiles and precise repeats. Check panel gaps, door jambs, reflections and mesh topology, and split and reassemble static Blender and glTF meshes with Geometry Nodes. Preserve editable Mirror, Bevel, Solidify and Subdivision Surface cages. Use for hard-surface repair, wheel arches and rims, vehicle glass and seals, PBR finishes, UV checks, material variants, render comparisons, exploded views and modular game props.
---

# Blender Parts Workshop

Build the requested change as separately editable components. Start with the asset’s silhouette, visible defects and target camera. Record units, axes, pivot, dimensions, materials, UV conventions, contact points and any triangle or draw-call budget. Keep a recoverable original. If the task involves a rig, animated transform, constraints or shape keys, use an appropriate rig-aware editing path. The helper works on static meshes.

## Choose the visual target

Before changing a surface, write one short testable goal for the part. For example, the windshield should carry a continuous strip reflection from the hood seal to the roof, with the original opening and trim intact. Compare the nearest inspection camera with the smallest intended view. Keep the current asset, reference artwork and ungraded baseline side by side.

- Before a new vehicle or a major rebuild, use [vehicle drawings and independent review](references/design-review.md) and [drawing_check.py](scripts/drawing_check.py). Check proportions and handedness first. Keep fixed measurements through assembly and reimport. When a team is requested, separate dimensions and sketch review, two design assignments, independent surface inspection, and texture and color work.
- For cars, boats, props, structures, stylized assets or generated meshes, use [the visual workflow](references/look-development.md) to separate silhouette, curvature, surface response and color problems. Fix the earliest cause first. Do a focused second pass where the evidence still shows a defect.
- For engineered curves, lines, repeated details or a hand-shaped look, use [precision geometry](references/precision.md) and [part_math.py](scripts/part_math.py). Apply the same dimensions, datums and fitted curves across related parts, including trim, window frames, grilles, guards and rims. Measure the evaluated result and inspect reflections.
- For a new car, body panel repair, wheel arch, intake or rim, use [car bodywork and wheels](references/car-bodywork.md). Establish the axle and section guides first. Check the coarse form against multiple views before sharpening it. Keep the original cage editable.
- For a reflection kink, uneven shut line, panel thickness or door opening, use [panel fit and topology](references/panel-fit.md). Preserve the good neighbour, match the surface slope across the planned cut and check the subdivided gap before building the jamb.
- For a windshield, side window, backlight or its seals, read [vehicle glass](references/vehicle-glass.md). Start from measured sections, loft the glass, then check an independent shell cut, reflection strips and the actual garage camera. Keep the donor intact.
- For actual PBR recipes, named UVs, colors and camera comparisons, see [finishes and proofs](references/finishes.md). Read this before remapping a textured part. The Parts sidebar and all scripts work without external extensions.
- For an interactive repair, consult [optional free Blender and Superhive tools](references/addons.md) when useful. Verify the installed version and use existing local tools first. Keep external downloads, preset libraries and paid upgrades separate from the asset edit.

## Work interactively

To use the optional Parts sidebar, start Blender with [scripts/panel.py](scripts/panel.py) after the working file. Keep the scripts and assets folders together. The panel loads for this session and uses the existing node graph. It does not install an add-on. Native assemblies remain usable without it.

```text
blender --disable-autoexec COPY.blend --python PANEL
```

Open the 3D viewport’s sidebar with N and choose **Parts**. Start with one assembly per scene.

1. For a fresh static source select the mesh objects, choose how to separate them, then **Split selected meshes**. Work in a new file via Save As. For an existing workshop choose a part directly.
2. **Isolate** lets you model one piece. **Check fit** shows the adjacent pieces in wireframe. Use Tab for Edit Mode. The input objects stay hidden from renders. Use **Assemble** to return to the whole model. **Explode** and the Spread slider expose the joins.
3. **New part design** makes a separate mesh with separate material settings and links it in place. Image textures remain shared. Duplicate those before painting. Use the previous design’s button to compare or revert. Keep the original in the scene. The **Mark reviewed** flag records your own inspection. It does not certify fit.
4. **Try a finish** lets you choose a used material and create a separate design. Pick a surface response or tune individual controls. Use the View selector for Material Preview. Image tint affects the entire texture including lettering. For a masked change, author the mask separately. Use the original design button to revert.
5. **Check** resets the pose, checks every component and enforces the triangle limit if nonzero. **New GLB** exports a new file. Use the command line for a packed slot, audit report or batch exports. Never replace production inputs without inspecting the final render. Save a separate workshop copy to retain alternatives.

## Set up the graph

For an **existing Workshop**, skip split. Inspect returns the linked parts, active designs and used materials. For shader and UV details, start with proof.py --audit-only as shown in [the inventory example](references/finishes.md).

Run [scripts/workshop.py](scripts/workshop.py) with Blender in background mode. Substitute absolute paths and an unused output directory for each step. The helper uses Blender's bundled Python and requires no add-ons. It was tested with Blender 5.3.

```text
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python WORKSHOP -- inspect INPUT --by shells --out INSPECTION
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python WORKSHOP -- split INPUT --by shells --rename LABELS.json --out STAGE
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python WORKSHOP -- assemble STAGE/Workshop.blend --edits EDITS.json --glb --out RESULT
```

- Inspect a `.blend`, `.glb` or `.gltf`. Read `Review.json` before choosing a decomposition. Use `--objects "Body" "Rim"` to work on an explicit subset when the file contains additional LODs, proxies or unrelated assets. Default input is visible renderable meshes.
- For whole objects with live local Mirror, Bevel, Solidify or Subdivision Surface modifiers, use **Objects → Keep modeling cages** or `split INPUT --by objects --keep-cages --out STAGE`. Check [cage requirements](references/car-bodywork.md#bring-the-cage-into-workshop) first. Compare the base mesh with the `viewport` bounds and triangle count in the inspect report. Ordinary split expects modifier-free inputs.
- Add `--topology` to `inspect` for face types, poles, edge connectivity and winding on the base mesh and any modified viewport surface. Use [the report guide](references/panel-fit.md#read-the-topology-report) to locate issues and distinguish deliberate openings from faults.
- Prefer meaningful existing objects or face groups. `--by objects` uses object names. `--by groups` assigns a face when every corner has weight above 0.5 in the same vertex group. It retains unassigned faces in Remainder and reports ambiguities. `--by materials` keeps material boundaries. `--by islands` follows topological connectivity. `--by shells` also follows coincident edges across glTF UV and normal seams, without welding. The latter can connect two parts that intentionally share a whole edge.
- Inspect the region boundaries in Blender. For fused surfaces, draw or compute meaningful face masks on a copy. Define unambiguous vertex groups or separate objects along real seams, especially at windows, wheels, metal trim and sockets. Use `--rename` for names and grouping. A JSON map such as `{"Island 002":"Seats","Island 003":"Seats"}` groups those regions from a single source. With multiple meshes, qualify each region as `Object name / Region name`. Limit or consolidate small fragments before raising the helper's graph limit with `--max-parts`.
- For a new asset, author separate objects or semantic vertex groups as you build. Use an existing local Blender script when it already constructs those regions. To embed the workflow in that script, import `workshop` from the scripts directory, call `a,parts=workshop.workbench(objects,'groups')`, then `workshop.save_graph(a,parts,dest,glb)` with pathlib paths. Pass no GLB path if only an editable assembly is wanted.

## Refine individual parts

Open `Workshop.blend`. The Assembly modifier's **Explode** slider separates the parts for inspection. Select Assembly in the Geometry Nodes workspace to see each named branch feeding Join Geometry. Source meshes are hidden. The input pieces are under **Parts | Edit individually**. Hide Assembly to work directly on a revealed input, then hide the input and reveal Assembly for review. Keep the Object Info link to each edited piece. Preserve object origins, fit lines and seat or axle contacts. Rebuild a lumpy hard surface from measured edge loops if shading alone cannot fix it. Check reflected highlights across seams. Keep seals and hardware sharp.

For repeatable adjustments use `--edits` with the exact part names. Values are applied once per invocation. Offsets use scene units in world axes. Scale uses the part's local axes about its bounding-box centre. Bevel width uses local mesh units. Angle is the bevel threshold in degrees. A `finish` replaces that piece's material slots with one constant linear RGB material. Omit it for textured or palette-coded parts.

If seam-split edges prevent a bevel, confirm that only duplicate positions in that part should connect. The optional `weld` field uses a distance in local mesh units before beveling. Test a tolerance smaller than any intentional gap and verify UV corners on reimport. A no-op bevel fails the check.

```json
{"Seats":{"bevel":0.008,"segments":2,"angle":35},"Deck":{"offset":[0,0,0.005]}}
```

## Fit glass to a vehicle

On a saved static Workshop copy, select **Parts → Fit glass copy…** and choose a measured JSON profile. This runs [glazing.py](scripts/glazing.py) in a separate offline Blender process. It leaves the active scene alone and creates a numbered sibling folder. The label on the old assembly stays available until you open the new file.

- Establish the header, cowl, pillar endpoints and intermediate cross sections from the real car. Use [the test profile](assets/pane-example.json) as a schema. Replace its dimensions and backing names for each donor.
- Keep the smooth pane, gasket, metal reveal and optional wiper parts individually editable. Use [glass_review.py](scripts/glass_review.py) for the independent aperture cut, GLB re-import and optional strip-light renders.
- For a solid, fused donor use the opaque preview with the matching material in the engine. Document any simulated cabin. For transparent glazing, use verified openings, a real interior and the renderer’s transmission path. Follow the [fit and inspection instructions](references/vehicle-glass.md) for either workflow.

## Texture a part without flattening its material

Use [scripts/pbr.py](scripts/pbr.py) on a split Workshop. Retain one Principled BSDF directly connected to the active Surface. The example changes only the specified material on the **linked** design. Other slots, retired designs and the source file are preserved. Save to a fresh path. Map paths are relative to the JSON file.

```json
[
  {"part":"Greenhouse","material":"Smoked glass","preset":"glazing","color":"#101F2A"},
  {"part":"Left quarter","material":"Ceramic primer","uv":"Surface",
   "maps":{"color":"paint.png","normal":"paint-normal.png","roughness":"paint-roughness.png"},
   "strength":0.35,"coat":0.5}
]
```

```text
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python PBR -- STAGE/Workshop.blend maps.json Painted.blend
```

Use the absolute path to the script for PBR. Run assemble on Painted.blend without a flattening finish. See [the complete recipe and UV rules](references/finishes.md) for all options. Use sRGB for ordinary color images and non-color data for scalar maps and OpenGL tangent normals. For a painted part, adjust the existing relief with a strength-only recipe. Keep the recorded artwork unless replacement was requested.

## Inspect the finish

Run [scripts/proof.py](scripts/proof.py) as PROOF on a disposable session. It creates a new review folder with a local, offline comparison page, images and a machine-readable report. Use the same coordinates for all inputs. Replace Greenhouse with a real part name, or omit the detail option.

```text
blender -b -t 6 --factory-startup --disable-autoexec --python-exit-code 1 --python PROOF -- RESULT/Workshop.blend --before STAGE/Workshop.blend --export RESULT/Assembled.glb --detail Greenhouse --shots studio strip clay zebra distance --out CHECK
```

Inspect the images yourself. Use the clay and reflection bands to separate shape and corner-normal faults from texture noise. Check the real paint under soft and grazing light. Verify color separation in grayscale, legibility at distance and the reimport from the same camera. Read warnings in Surfaces.json. Record what you fixed and what remains uncertain. A clean report alone cannot approve a surface.

## Reassemble and verify

- Run `assemble` on the saved working file. It checks part links, triangle totals, UV layers, positions, degeneracies and the return from an exploded view. The optional `--triangles N` enforces a requested ceiling. A change in part fit can be intentional. Compare the original and revised bounds and inspect the actual joins.
- Use `--glb` for a disposable evaluated export at zero explosion. Only use `--packed-slot NAME` when the game already reconstructs the palette from UVs. It replaces the export's material slots with a single named slot. Preserve the editable file with its individual materials.
- Read the GLB primitive and texture summary in Review.json. Check the export after reimport. Compare fixed angles, including gameplay distance, in the intended renderer. Verify UV shading, normals, textures, material count, silhouette, ground contact, collision, moving attachments and LODs where applicable. Report any untested target. Keep the final workshop, game file and inspection reports identifiable.
