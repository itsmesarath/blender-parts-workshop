# Finishes and proofs

Use Blender 5.3 with the complete skill folder. Replace PBR, PROOF and WORKSHOP with absolute paths to the corresponding scripts and use fresh output paths. The CLI loads files with embedded scripts disabled.

## A quick surface inventory

```text
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python PROOF -- STAGE/Workshop.blend --audit-only --out INVENTORY
```

Read INVENTORY/Surfaces.json. Match a row by part, design and used material. The numeric slot is for inspection. Use exact, case-sensitive part and material names in recipes. An older copy might have Blender's numeric suffix. Use the actual name from the inventory. New Workshop copies remember their original material name. An ambiguous match fails. In scenes with alternatives, the linked node determines the active design.

## Make a non-destructive change

```json
[
  {"part":"Greenhouse","material":"Smoked glass","preset":"glazing","color":"#101F2A"},
  {"part":["Left quarter","Right quarter"],"material":"Ceramic primer",
   "preset":"lacquer","strength":0.12},
  {"part":"Rear wing","material":"Twill","coat":0.35,"coat_roughness":0.24}
]
```

```text
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python PBR -- STAGE/Workshop.blend finishes.json Painted.blend
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python WORKSHOP -- assemble Painted.blend --glb --out RESULT
```

The example assumes an existing wrap with a tangent normal on both quarter panels. Omit strength when the part has no normal map. For a mask, decal or material change that requires new artwork, use a copy of the images. A material copy still references the original images.

| Field | Meaning |
| --- | --- |
| part, material | Required. Choose one part or an explicit list. Use one recipe per target slot. Identical source materials in the same list can share a new material. |
| preset | Set only free inputs. Keep linked textures. Explicit numeric values override preset defaults on unlinked inputs. |
| color | Constant sRGB hex such as #B88446. Converted to scene-linear RGB for Blender's default color configuration. Existing linked color inputs are protected. The legacy workshop.py finish command uses linear triples and replaces all slots on that part. |
| tint | Multiply a direct color image by a #RRGGBB factor in linear light. This darkens or filters the entire image including text and pale decals. Use white to keep colors unchanged. For selective recolor, author a separate masked map. |
| roughness, metallic, coat, coat_roughness | Explicit numeric constants in [0,1]. Any linked input is protected against replacement with a constant. |
| strength | Number in [0,1]. Controls a new or directly linked tangent Normal Map. New normal images default to 1. Start lower for fine relief, then compare. |
| maps | A dictionary of role to filename. Resolve paths from the recipe file. Supplied images are loaded separately by encoding and packed into the new file. |
| uv | Exact UV layer for supplied maps. Defaults to the render UV. The image sampler and the tangent node use this layer. Only the faces in this slot are checked for collapse. |
| replace | Boolean. Leave off unless replacing a specific occupied map input on a copy is intentional. Unmentioned channels stay connected. |

### Starting points

Presets are art-direction choices. Calibrate them against the asset reference, renderer and scale. The table gives metallic, roughness, coat weight and coat roughness for **unlinked** inputs.

| Key | Material | Metallic | Roughness | Coat | Coat roughness |
| --- | --- | --- | --- | --- | --- |
| lacquer | Glossy painted shell | 0 | .30 | .65 | .15 |
| enamel | Satin coating | 0 | .42 | .20 | .29 |
| glazing | Opaque dark window proxy | 0 | .085 | .34 | .075 |
| alloy | Smooth exposed metal | 1 | .30 | 0 | .25 |
| polymer | Molded trim | 0 | .44 | .06 | .36 |
| rubber | Dry tire or gasket | 0 | .69 | 0 | .40 |
| timber | Sealed board | 0 | .48 | .19 | .35 |
| masonry | Dry stone or concrete | 0 | .78 | 0 | .40 |

Glazing requires opaque alpha and zero transmission. For transparent glass, retain the specific optical shader and check it in the target application. A shader with multiple BSDFs, a group driving Surface or procedural inputs may need a separate bake. Preserve the editable original.

## Map roles and packing

```json
[
  {"part":"Cabinet","material":"Enamel","uv":"Surface",
   "maps":{"color":"case.png","normal":"case-normal.png","orm":"case-orm.png"},
   "preset":"lacquer","strength":0.24}
]
```

- Use ordinary sRGB color artwork for color. Convert linear HDR color deliberately. Roughness, metallic, normal, mr and orm are non-color data. Separate scalar maps should be grayscale. Convert inverted gloss only when its definition is known.
- Choose either separate metallic and roughness images, an mr image (green roughness and blue metallic), or orm (adds red ambient occlusion). Only orm connects the red channel to the glTF Material Output group. That socket is for interchange. Do not bake another copy of AO into pigment. Check the actual channels after export.
- Supply tangent-space +Y normals. Check the receiving importer before performing any conversion. Do not flip the green channel twice. Blender's GLB exporter calculates tangents from one active UV set on the disposable mesh. The helper uses the matched normal UV and rejects conflicting tangent bases. Bake to a shared layer or export the independent groups separately.
- Confirm UV ownership before attaching a map. Deliberate palette cells, trims, repeats and mirrored islands require different treatment. Preserve packed UVs. Create a distinct mapped layer if the original encodes an ID. Check seams, overlap, edge padding, labels and mip behavior visually.

## Make a comparison

```text
blender -b -t 6 --factory-startup --disable-autoexec --python-exit-code 1 --python PROOF -- RESULT/Workshop.blend --before STAGE/Workshop.blend --export RESULT/Assembled.glb --detail Greenhouse --shots studio detail strip clay zebra distance --width 1280 --samples 24 --out CHECK
```

Open CHECK/Review.html alongside its PNGs. Select a version, choose Compare and move the divider. The material panel follows the selected version on the right. Filter by part or material and inspect flagged rows. See Surfaces.json for full per-slot results. All cameras are fitted once to the current model. Other inputs must have the same orientation, scale and location. A GLB reimport typically consolidates part slots.

- **studio** shows material separation under white panels. **strip** moves the light to expose roughness and ripples. **clay** replaces materials. **zebra** uses reflected bands without texture normals. **detail** frames the named part in context. **distance** tests small-scale readability at 360 px by default. This is a static review scene.
- Control viewpoints with three numbers after --eye, --detail-eye or --far-eye. These give the direction from the subject toward the camera in Blender XYZ. --detail adds a close-up and frames the bands on that part. --distance-width changes the small view. Lock --exposure and --transform across comparisons. The default transform is Khronos PBR Neutral. AgX is available.
- Equipment lighting and any source compositor or promotional grade are isolated from the test. The review does not modify the source. It uses Cycles on CPU. For a quick pass use --width 800 --samples 8. Check final close-ups at delivery resolution and adequate sample count.
- Density uses evaluated world area and scene units. The report gives the area-weighted 10th, 50th and 90th percentiles in px/m. Stretch compares principal magnifications within each triangle. A 95th percentile over 4 prompts inspection. It can be deliberate. Mirrored and tiled triangles are counted separately. Unknown coordinate networks need manual review.
- Source swatches approximate frequent colors in ordinary 8-bit sRGB images up to 16 megapixels. They describe the image before tint, UV coverage, shading or tone mapping. Empty swatches can mean float data or a custom network. Compare the actual renders and their exported equivalent.

Keep the inspection evidence separate from approval. Record whether the target engine and device were tested.
