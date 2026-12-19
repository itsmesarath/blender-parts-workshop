---
name: blender-parts
description: Split static Blender or glTF models into identifiable parts, design and refine each piece, then assemble and verify the result with a native Geometry Nodes graph. Use for part-level 3D asset work, exploded views, and modular game-prop repair.
---

# Blender Parts Workshop

Build the requested change as separately editable components. Start with the asset’s silhouette, visible defects and target camera. Record units, axes, pivot, dimensions, materials, UV conventions, contact points and any triangle or draw-call budget. Keep a recoverable original. If the task involves a rig, animated transform, constraints or shape keys, use an appropriate rig-aware editing path. The helper works on static meshes.

## Work interactively

To use the optional Parts sidebar, start Blender with [scripts/panel.py](scripts/panel.py) after the working file. Use the script next to its matching workshop.py. The panel loads for this session and uses the existing node graph. It does not install an add-on. Native assemblies remain usable without it.

```text
blender --disable-autoexec COPY.blend --python PANEL
```

Open the 3D viewport’s sidebar with N and choose **Parts**. Start with one assembly per scene.

1. For a fresh static source select the mesh objects, choose how to separate them, then **Split selected meshes**. Work in a new file via Save As. For an existing workshop choose a part directly.
2. **Isolate** lets you model one piece. **Check fit** shows the adjacent pieces in wireframe. Use Tab for Edit Mode. The input objects stay hidden from renders. Use **Assemble** to return to the whole model. **Explode** and the Spread slider expose the joins.
3. **New part design** makes a separate mesh with separate material settings and links it in place. Image textures remain shared. Duplicate those before painting. Use the previous design’s button to compare or revert. Keep the original in the scene. The **Mark reviewed** flag records your own inspection. It does not certify fit.
4. **Check** resets the pose, checks every component and enforces the triangle limit if nonzero. **New GLB** exports a new file. Use the command line for a packed slot, audit report or batch exports. Never replace production inputs without inspecting the final render. Save a separate workshop copy to retain alternatives.

## Set up the graph

Run [scripts/workshop.py](scripts/workshop.py) with Blender in background mode. Substitute absolute paths and an unused output directory for each step. The helper uses Blender's bundled Python and requires no add-ons. It was tested with Blender 5.3.

```text
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python WORKSHOP -- inspect INPUT --by shells --out INSPECTION
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python WORKSHOP -- split INPUT --by shells --rename LABELS.json --out STAGE
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python WORKSHOP -- assemble STAGE/Workshop.blend --edits EDITS.json --glb --out RESULT
```

- Inspect a `.blend`, `.glb` or `.gltf`. Read `Review.json` before choosing a decomposition. Use `--objects "Body" "Rim"` to work on an explicit subset when the file contains additional LODs, proxies or unrelated assets. Default input is visible renderable meshes.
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

## Texture a part without flattening its material

Use [scripts/pbr.py](scripts/pbr.py) on a split Workshop with an active UV set. The example below applies only to the material named Ceramic primer on Left quarter. The helper duplicates that material, leaves other parts alone, packs the supplied images, and saves a new file. Image paths are relative to the JSON file. Use a single Principled BSDF directly connected to the active output. Check UV seams and orientation before painting.

```json
[
  {
    "part": "Left quarter",
    "material": "Ceramic primer",
    "maps": {"color": "paint.png", "normal": "paint-normal.png", "roughness": "paint-roughness.png"},
    "strength": 0.35,
    "coat": 0.5
  }
]
```

```text
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python PBR -- STAGE/Workshop.blend maps.json Painted.blend
```

Replace PBR with the absolute path to pbr.py. Supply any subset of color (sRGB), roughness, metallic and normal (non-color data). Use separate grayscale scalar maps and OpenGL tangent-space normals. Confirm an existing link can be replaced before setting `"replace": true`. Supply each target part and slot once. Run assemble on Painted.blend and omit finish on the mapped part. The GLB exporter writes tangents for UV meshes using normal maps. Check material assignments, reflected light, scale and seams in a render of the reimport. A UV layer alone does not demonstrate that a texture made it across.

## Reassemble and verify

- Run `assemble` on the saved working file. It checks part links, triangle totals, UV layers, positions, degeneracies and the return from an exploded view. The optional `--triangles N` enforces a requested ceiling. A change in part fit can be intentional. Compare the original and revised bounds and inspect the actual joins.
- Use `--glb` for a disposable evaluated export at zero explosion. Only use `--packed-slot NAME` when the game already reconstructs the palette from UVs. It replaces the export's material slots with a single named slot. Preserve the editable file with its individual materials.
- Check the export after reimport. Compare fixed angles, including gameplay distance, in the intended renderer. Verify UV shading, normals, textures, material count, silhouette, ground contact, collision, moving attachments and LODs where applicable. Report any untested target. Keep the final workshop, game file and inspection reports identifiable.
