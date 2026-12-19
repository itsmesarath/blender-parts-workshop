# Blender Parts Workshop

A Codex skill for splitting static Blender and glTF meshes into editable parts. An ordinary Geometry Nodes modifier puts them back together. Drag **Explode** to check the joins or open a single part to try another design.

[![Kestrel 09 with the finished racing wrap](docs/kestrel.jpg)](https://github.com/itsmesarath/blender-parts-workshop/releases/download/v1.0.0/Blender-Parts-Workshop.mp4)

[Watch the 64-second tutorial (MP4)](https://github.com/itsmesarath/blender-parts-workshop/releases/download/v1.0.0/Blender-Parts-Workshop.mp4) · [English captions](https://github.com/itsmesarath/blender-parts-workshop/releases/download/v1.0.0/English.srt) · [Download the textured GLB](https://github.com/itsmesarath/blender-parts-workshop/releases/download/v1.0.0/Assembled.glb)

## Install the skill

In Codex, ask the skill installer to install just this directory.

```text
$skill-installer install https://github.com/itsmesarath/blender-parts-workshop/tree/main/skills/blender-parts
```

Restart Codex after installing. Try this on a copy of your own static model.

```text
$blender-parts Inspect my coupe by vertex groups. Show me the part names
and flag ambiguous faces. Split a copy, widen only the rear wing by 12%
on its local Y axis, then reassemble and check the exported GLB.
```

See the [skill guide](skills/blender-parts/SKILL.md) for material, island, object and shell splitting, face assignments and edit parameters. Use a rig-aware workflow for skeletons, shape keys and animation.

## Rebuild Kestrel 09

This example starts with **one mesh**. The design script creates named groups for the wheels, glass, wing and body panels. The skill uses those groups to find the parts. You can run the demo without Codex.

Clone this repository. From its root, run the following with Python 3 and Blender 5.3 on your path. Pass `--blender "path/to/blender"` if needed. Use a fresh output directory for each build.

```sh
python examples/build.py --out build
```

| Step | What to look at |
| --- | --- |
| Model | [kestrel.py](examples/kestrel.py) builds the coupe in metres, nose along −X, Z up. |
| Inspect | Open `build/inspection/Review.json` and check the 27 named groups. |
| Split | Open `build/split/Workshop.blend`, select Assembly and move **Explode** in the modifier. |
| Design | [wrap.py](examples/wrap.py) packs the door graphics, deck stripes, carbon weave and rubber maps. Customize the palette there. |
| Fit | [edits.json](examples/edits.json) scales the wing to 112% of its original width. A constant finish would replace its texture slots, so this edit changes only the geometry. |
| Verify | Compare `build/result/Review.json` with `build/reimport/Review.json`. The demo checks the part count, triangle count, bounds and presence of a UV layer on reimport. |

![Exploded coupe with the wheels and panels separated](docs/exploded.jpg)

Keep **build/result/Workshop.blend** to edit the assembly. **build/result/Assembled.glb** is the static export. The reference build has 99,662 triangles, one UV layer and 15 embedded images. This is a studio demonstration model. Check collision, LODs, material costs, backfaces and fit in your target renderer before using it in a game.

### Texture one panel

[Use the PBR helper](skills/blender-parts/SKILL.md#texture-a-part-without-flattening-its-material) for a material on a single part. It supports color, roughness, metallic and tangent normal maps. The example car generates its own maps. Change the pigments in [wrap.py](examples/wrap.py) to make a new livery.

The export was checked with the [Khronos glTF Validator](https://github.com/KhronosGroup/glTF-Validator). The reference run returned zero errors and zero warnings. Unused UVs and tangents on solid materials can appear as informational messages. To repeat the check, run the validator on your own result.

Technical references include [Khronos's material exporter](https://github.com/KhronosGroup/glTF-Blender-IO/blob/main/addons/io_scene_gltf2/blender/exp/material/pbr_metallic_roughness.py) and [BlenderProc's material utilities](https://github.com/DLR-RM/BlenderProc/blob/main/blenderproc/python/material/MaterialLoaderUtility.py). Neither library is required to build the car.

### Optional Blender sidebar

From the repository root, launch the matching panel for this session.

```sh
blender --disable-autoexec build/result/Workshop.blend --python skills/blender-parts/scripts/panel.py
```

Press **N** in the 3D viewport and open **Parts**. Choose a part, use **Isolate** to edit it, then **Check fit** and **Assemble**. The node graph still works when the panel is closed.

The skill and example code are available under the [MIT license](LICENSE). Created by [9Lumen Studios](https://www.youtube.com/@9lumenstudios).
