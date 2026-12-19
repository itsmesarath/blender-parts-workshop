# Optional free Blender tools for parts and finishes

Choose tools to address the visible fault. Every Workshop command runs without these external extensions. Use **Edit → Preferences → Get Extensions** for the [official free catalog](https://extensions.blender.org/about/). A listing or minimum version does not prove a specific operation works on the current workstation. Do not silently install, enable, upgrade or fetch external assets.

## Which tool earns its place?

| Symptom or job | First choice | How to use it with the Workshop |
| --- | --- | --- |
| Wavy windshield or hull | [Surface Diagnostics](https://extensions.blender.org/add-ons/surface-diagnostics/) | Inspect reflection bands and the curvature graph on a copy. Compare with the Workshop zebra and strip shots. A kink in both views directs attention to shape or normals. Keep diagnostic materials and helpers out of the assembly. |
| A dent in a row of otherwise clean quads | [EdgeFlow](https://extensions.blender.org/add-ons/edgeflow/) | In a new design, fit a few interior loops to their neighbors. Preserve the perimeter, seal and hard lines. For a triangulated scan with no usable loops, build a fitted patch first. [Operator behavior](https://github.com/BenjaminSauder/EdgeFlow#readme) |
| Repeatable vents, trim, brackets or bridge fittings | [ND](https://extensions.blender.org/add-ons/nd/) | Use editable booleans, bevels and repeated features on a **part design**. Keep the master and cutters. Check the evaluated result at the actual camera. [Toolkit scope](https://github.com/hugemenace/nd#readme) |
| Hard-to-read modifier stack | [Modifier List, Dan-Gry fork](https://extensions.blender.org/add-ons/modifier-list-fork/) | Inspect the part's stack and isolate the modifier causing a crease. Preserve the assembly graph. UI convenience alone does not improve shading. Prefer the Blender Extensions version to older fork mirrors. |
| Mismatched decal, weave or plank scale | [Texel Density Checker](https://extensions.blender.org/add-ons/texel-density-checker/) | Use actual map dimensions, including non-square maps. Compare adjacent exposed panels. [UniV](https://extensions.blender.org/add-ons/univ/) can help unwrap or straighten a new island. Preserve intentional mirroring, trim sheets and palette lookup UVs. [Checker details](https://github.com/mrven/Blender-Texel-Density-Checker#readme) |
| Multi-layer enamel, road wear or deck stains | [Ucupaint](https://extensions.blender.org/add-ons/ucupaint/) | Make an independent image copy before painting. Separate pigment, roughness and height, then bake selected channels. Keep an editable source and use ordinary maps for interchange. Check [release notes](https://github.com/ucupumar/ucupaint/releases) for Blender version and baking fixes. |
| Team graphics and original race numbers | [LiveryHelper](https://extensions.blender.org/add-ons/livery-helper/) | Prototype artwork across several panels. Inspect both sides for reversed lettering. Bake the projections to the final UVs before interchange. The placement helpers do not travel with a GLB. |
| Inconsistent color choices | [Color Palette](https://extensions.blender.org/add-ons/wittyming-color-palette/) | Keep a small set of approved shader swatches. Record the sRGB hex values in the recipe. Check the exported color factor or image and verify under the same lighting. |
| Complex procedural surface | [The Better Baker](https://extensions.blender.org/add-ons/thebetterbaker/) | Bake a duplicate at the delivery dimensions. Inspect seams and the actual output channels. Do not infer the order of packed channels from a filename. |
| Hand-tuned showroom lighting | [Light It Up](https://extensions.blender.org/add-ons/light-it-up/) | Stage softboxes and reflection lines in a separate presentation scene. Keep neutral comparisons locked. |
| Final promotional grade | [Colorista](https://extensions.blender.org/add-ons/colorista/) | Compare the ungraded export first. Apply [AgX grading](https://github.com/AIGODLIKE/Colorista#readme) on a separate presentation version. Preserve the neutral evidence. This does not update game materials. |
| Roadside tree or shrub silhouettes | [Sapling Tree Gen](https://extensions.blender.org/add-ons/sapling-tree-gen/) | Keep a procedural source. Generate a few distinct families, then make static LOD copies for mesh work. Check alpha costs, scale and repetition at race distance. |

For a clean direct image set, try the bundled [Node Wrangler](https://docs.blender.org/manual/en/latest/addons/node_wrangler.html) or the Workshop recipe first. Inspect inferred color spaces and links after any automatic setup.

## Superhive $0 shortlist

Price and compatibility are listing evidence from 19 December 2026. Recheck the selected variant at download. A listed Blender version is a starting point for a local trial. Keep external packages optional.

| Tool and free edition | Best first test | What to keep in mind |
| --- | --- | --- |
| [Solidify Plus](https://superhivemarket.com/products/solidify-plus) • 4.5–5.3 | Give a thin window frame, shield or boat rim a real return edge so it catches a highlight. | This is a Geometry Nodes tool. Free includes rim loops, inset and a normals fix. Rim UVs, custom profiles and advanced edge weighting are paid. Review the evaluated mesh and retain the master. |
| [AutoUV](https://superhivemarket.com/products/free-addon-autouv) • 3.4–5.3 | Unwrap an unpainted shed, pier fitting or guardrail copy. | Choose Free Download. Compare distortion and seam placement against the previous UVs. Never auto-unwrap a finished wrap or a game lookup layer. |
| [Signage Free](https://superhivemarket.com/products/signage-free) • 5.2–5.3 | Create original garage plates, roadside light boxes or neon lettering. | [The manual](https://superhivemarket.com/products/signage-free/docs) lists three sign types. Check a distant view. Bake or simplify emissive geometry for mobile. |
| [Free Snow & Ice Generator](https://superhivemarket.com/products/free-snow/) • 4.5–5.3 | Test a seasonal roof or sheltered bridge abutment on a separate copy. | Choose the free option. Inspect silhouette, underside leakage, bounds and triangle cost before keeping generated detail. |

### Candidates to test before adopting

- [Decal Beast Free](https://superhivemarket.com/products/decal-beast-free) supports placing and adjusting original decals. The standalone page lists 4.5–5.0, while the [creator's bundle](https://superhivemarket.com/bundles/free%20addons) includes 5.3. The 1.0.1 shader group loaded in a local 5.3 test. Check the placement controls in the viewport. One-click baking and atlas tools belong to the paid edition. LiveryHelper or native UV artwork can cover the first trial.
- [Sanctus Bake](https://superhivemarket.com/products/sanctus-bake/faq) offers free socket baking. The page lists through 5.2. Test an isolated Principled input. Check actual RGB data and roughness after export.
- [Edge Wear](https://superhivemarket.com/products/edge-wear-) lists through 5.1. Try it on exposed metal at a hinge or a loading lip. Keep glass and intact clearcoat clean. Bake procedural masks before delivery.
- [Surface Blend](https://superhivemarket.com/products/surface-blend) and [Scatter by KIRI Engine](https://superhivemarket.com/products/scatter-by-kiri-engine) list through 5.2. Useful trials include contact transitions at a foundation and roadside vegetation layout. Live proximity masks and instancing need a deliberate engine handoff.
- Prefer the free Blender Extensions versions of [Texel Density Checker](https://extensions.blender.org/add-ons/texel-density-checker/) and [Light It Up](https://extensions.blender.org/add-ons/light-it-up/). The [checker listing](https://superhivemarket.com/products/texel-density-checker) and [lighting FAQ](https://superhivemarket.com/products/light-it-up/faq) distinguish the storefront offers.

Separate add-on licensing from the rights to bundled artwork, fonts, decals and scans. For a commercial game, keep provenance with each asset. Do not copy store demonstration graphics into a livery.

## Using the local add-ons

These are observations from a separate Blender 5.3.0 test with user-supplied packages. Check the actual installation on other machines. No dependency is required to run the Workshop. Test on copies and preserve the starting look before trying a new tool.

| Where to look | What worked on a sample | How to use it |
| --- | --- | --- |
| 3D Viewport → N → Decal Beast | Decal Beast Free 1.0.1 added its **Add Decal** group and attached a controller. | Use original PNGs with alpha. If the node group is blank choose **Add Decal**. Check the graphic across joins, then bake or rebuild the decal on the final UVs. Keep only one version of this add-on enabled. |
| 3D Viewport → N → Signage | Signage Free 1.0.0 made a plate sign with 246 new objects in the test. | Keep signs outside the car assembly. Simplify a static copy for distant scenes. Check lettering and exposure at the intended distance. |
| 3D Viewport → N → MK Tools | MK Edge Wear Plastic 0.14.0 inserted a wear group in the active material. | Give the test part a single-user material first. Limit wear to exposed painted plastics. Keep glass, seals and polished paint clean. Bake the chosen mask for export. |
| 3D Viewport → N → polygoniq | engon 1.12.0 registered its panels. | Check available packs before proposing a scatter or asset import. The manager and the content are separate. |
| 3D Viewport → N → LODs Maker by HuyKhoi2407 | A local 5.3 compatibility change to the collection argument let the v4 package generate six mesh levels. | Start from **one selected duplicate**. The tool moves the original selection to a collection and renames the active object. Inspect the result individually for silhouette pop, holes, glass seams and decal damage. Keep the master out of this operation. |
| 3D Viewport → N → AutoUV | AutoUV 1.0.2 projected and packed a test mesh. | The operator can remove an active UV layer. Reserve it for an unpainted copy. Check layer order, tangent orientation and overlaps before baking. |
| Asset Browser → UDIN DESIGN SHADERS | Free pack 2.0.2 exposed 63 materials. Paint, rubber and carbon loaded into the test scene. | Try **GLASS - windshield**, **RUBBER SEAL - black rough** and **METALLIC CARPAINT - candy red** on separate copies. Check curvature with a neutral strip first. Rebuild or bake for interchange and compare the reimport. |
| Asset Browser → Extra Shader Sockets | The legacy 3.6 file needed a compatible copy to insert the example group in 5.3. | Enter the node group to study its layout. This is a nine-input reference group with no output. It does not extend Blender's supported shader interface types. |

## Five-minute trial on a copy

1. Save a separate workshop and record the affected part, named design, camera, contact edges, UV purpose and budget. Keep the original file and source images.
2. Select **New part design** before modeling. For painted edits duplicate the images too. Change one surface, verify the contour in clay and check reflection lines under a strip.
3. For an existing model with live generators, keep its editable file. Split only a static evaluated duplicate. Resolve object-linked material overrides on that copy. Keep cutter, diagnostic and lighting objects separate.
4. Save, reopen and assemble at zero explosion. Compare the candidate and reimport with the same camera. Check that bevels and thin trim survived and that no temporary checker, light, cutter or diagnostic shader entered the export.
5. For game delivery, inspect the material in the engine and measure cost. Neither a Blender viewport grade nor a clean GLB proves the engine result.
