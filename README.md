# Blender Parts Workshop

A Codex skill for building and refining static Blender and glTF models as editable parts. A Geometry Nodes modifier puts them back together. Drag **Explode** to check the joins or open a single part to try another design.

> [!IMPORTANT]
> **[How we build our models with Codex subagents](docs/workflow.md)**
>
> One lead assembles the model. Five specialist roles cover measurements, bodywork, glass, finishes and independent surface inspection. See [the prompts and handoffs](docs/workflow.md#run-the-team) and [the grille gap our inspector caught](docs/workflow.md#the-grille-gap).

## Start with the team workflow

[Install the skill](#install-the-skill), attach your references and any existing model, then give Codex a brief like this.

```text
$blender-parts Use subagents to build a static coupe from my references.
Check the drawings and lock the wheel centres, scale and camera first.
Give bodywork and glass separate files and one shared opening profile.
Have a finish specialist develop the paint and graphics. Assemble a copy,
then have the dimensions and surface reviewers check the same revision.
Fix and recheck any defects. Return Workshop.blend and Assembled.glb.
Compare the reimport with the assembly and list any untested checks.
```

For a solo build, use [the same review passes](skills/blender-parts/references/design-review.md). To try the complete scripted example without Codex, [rebuild Kestrel 09](#rebuild-kestrel-09).

## Jackal 09 · One mesh, 45 editable parts

Can you turn the engine covers blue while keeping the brake calipers red? This 59-second walkthrough uses the Parts sidebar to isolate the engine, check its fit in wireframe, compare two finishes and restore the original. The car starts with named vertex groups. Both finishes keep all 225,032 triangles.

[![Jackal 09, a camouflaged off-road coupe in the studio](docs/jackal.jpg)](https://github.com/itsmesarath/blender-parts-workshop/releases/download/v1.1.0/Jackal-Workshop.mp4)

[Watch the tutorial (MP4)](https://github.com/itsmesarath/blender-parts-workshop/releases/download/v1.1.0/Jackal-Workshop.mp4) · [Vertical video](https://github.com/itsmesarath/blender-parts-workshop/releases/download/v1.1.0/Jackal-Workshop-Vertical.mp4) · [English captions](https://github.com/itsmesarath/blender-parts-workshop/releases/download/v1.1.0/English.srt) · [Release notes](https://github.com/itsmesarath/blender-parts-workshop/releases/tag/v1.1.0)

To try the same workflow with a copy of your own static model, name the vertex groups first. Then ask Codex to run the skill.

```text
$blender-parts Inspect my model by vertex group. Report ambiguous faces,
split a copy into editable parts and save a new Workshop.blend.
```

With the [optional Parts sidebar](#optional-blender-sidebar) loaded, filter by the part name. Choose **Isolate** and **Check fit**. Use **Try a finish** on the material you want to change, then **Use Original** to compare. Run **Check** and inspect the joins. The film uses custom keyframes for the staged arrivals.

## Kestrel 09 · Texturing a GT car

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

## Keep a car body editable

Follow [car bodywork and wheels](skills/blender-parts/references/car-bodywork.md) to register blueprint views, shape the wheel arches and intakes, and control reflections with weighted bevels. For a static half-body with local Mirror, Bevel, Solidify and Subdivision Surface modifiers, choose **Objects → Keep modeling cages** in the Parts sidebar. Each object keeps its editable cage and modifier stack. The triangle check and GLB use the full viewport surface.

Before a vehicle rebuild, [register the drawings and assign the review roles](skills/blender-parts/references/design-review.md). The offline drawing checker tests uniform scale, reading uncertainty and handedness from marked points.

For curved frames, grilles, guards, wheel sectors and repeat spacing, follow [precision geometry](skills/blender-parts/references/precision.md). The NumPy helper constructs matched profiles and measures the finished cuts. The geometry test builds a curved aperture and checks its mesh in Blender.

Use [panel fit and topology](skills/blender-parts/references/panel-fit.md) to carry a reflection across a shut line, finish the returns and fit a door jamb. The optional topology report separates the original cage from the surface produced by the modifiers.

```sh
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 --python skills/blender-parts/scripts/workshop.py -- split Car.blend --by objects --keep-cages --out build/body
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 --python skills/blender-parts/scripts/workshop.py -- inspect build/body/Workshop.blend --topology --out build/panel-review
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 --python tests/cages.py -- build/cage-tests
python -B tests/drawings.py
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 --python tests/part_geometry.py -- build/precision-tests
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 --python tests/panels.py -- build/panel-tests
```

## Fit vehicle glass

Start with a saved Parts Workshop assembly and [measure the opening](skills/blender-parts/references/vehicle-glass.md). Use **Fit glass copy…** in the Parts sidebar or run the commands below from the repository root with your own JSON profile. Each invocation needs a fresh output folder.

```text
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 --python skills/blender-parts/scripts/glazing.py -- Car.blend measured.json build/glass
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 --python skills/blender-parts/scripts/glass_review.py -- build/glass build/inspection --strips 1440
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 --python tests/glazing.py -- build/glass-tests
```

Open `Fitted.blend` to edit the pane, gasket, metal trim and optional wiper hardware. The runtime GLB is an exterior insert whose UV bands require a matching material. Verify it in the target renderer. The separate `Aperture.blend` lets you inspect the piece cut from a clean sheet at the same dimensions.

## Rebuild Kestrel 09

This example starts with **one mesh**. The design script creates named groups for the wheels, glass, wing and body panels. The skill uses those groups to find the parts. You can run the demo without Codex.

Clone this repository. From its root, run the following with Python 3 and Blender 5.3 on your path. Pass `--blender "path/to/blender"` if needed. Use a fresh output directory for each build.

```sh
python examples/build.py --out build/classic
```

| Step | What to look at |
| --- | --- |
| Model | [kestrel.py](examples/kestrel.py) builds the coupe in metres, nose along −X, Z up. |
| Inspect | Open `build/classic/inspection/Review.json` and check the 27 named groups. |
| Split | Open `build/classic/split/Workshop.blend`, select Assembly and move **Explode** in the modifier. |
| Design | [wrap.py](examples/wrap.py) packs the door graphics, deck stripes, carbon weave and rubber maps. Customize the palette there. |
| Fit | [edits.json](examples/edits.json) scales the wing to 112% of its original width. A constant finish would replace its texture slots, so this edit changes only the geometry. |
| Verify | Compare `build/classic/result/Review.json` with `build/classic/reimport/Review.json`. The demo checks the part count, triangle count, bounds and presence of a UV layer on reimport. |

![Exploded coupe with the wheels and panels separated](docs/exploded.jpg)

Keep **build/classic/result/Workshop.blend** to edit the assembly. **build/classic/result/Assembled.glb** is the static export. The reference build has 99,662 triangles, one UV layer and 15 embedded images. This is a studio demonstration model. Check collision, LODs, material costs, backfaces and fit in your target renderer before using it in a game.

## Finish and compare Kestrel 09

![Viridian Kestrel 09 under a studio strip light](docs/viridian.png)

The **Viridian** example reshapes the windshield and seal, rounds the mirror housings and applies a new emerald, cream and brass livery. Both examples keep 27 editable parts. The finished variant has 100,390 triangles and 15 embedded images.

Build the classic car above first, then run these commands from the same directory.

```sh
python examples/build.py --viridian --out build/viridian
blender -b -t 6 --factory-startup --disable-autoexec --python-exit-code 1 --python skills/blender-parts/scripts/proof.py -- build/viridian/result/Workshop.blend --before build/classic/result/Workshop.blend --export build/viridian/result/Assembled.glb --detail Greenhouse --detail-eye -0.83 -1 0.60 --shots studio detail strip clay zebra distance --width 1600 --samples 32 --out build/review
```

Open `build/review/Review.html` locally. Compare the three models under the same camera and light. Check the glass contour in the detail, strip and zebra views, then see which graphics survive at a distance. The clay and zebra materials are temporary. `Surfaces.json` records the material and UV checks. Use `--audit-only` for a report without rendering.

See [finish recipes](skills/blender-parts/references/finishes.md), [surface and color decisions](skills/blender-parts/references/look-development.md), [optional add-ons](skills/blender-parts/references/addons.md) and [research notes](docs/finish-research.md). Run the Blender checks in a fresh directory.

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python tests/finishes.py -- build/finish-tests
```

### Texture one panel

[Use the PBR helper](skills/blender-parts/SKILL.md#texture-a-part-without-flattening-its-material) for a material on a single part. It supports color, roughness, metallic and tangent normal maps. The example car generates its own maps. Change the pigments in [wrap.py](examples/wrap.py) to make a new livery.

The export was checked with the [Khronos glTF Validator](https://github.com/KhronosGroup/glTF-Validator). The reference run returned zero errors and zero warnings. Unused UVs and tangents on solid materials can appear as informational messages. To repeat the check, run the validator on your own result.

Technical references include [Khronos's material exporter](https://github.com/KhronosGroup/glTF-Blender-IO/blob/main/addons/io_scene_gltf2/blender/exp/material/pbr_metallic_roughness.py) and [BlenderProc's material utilities](https://github.com/DLR-RM/BlenderProc/blob/main/blenderproc/python/material/MaterialLoaderUtility.py). Neither library is required to build the car.

### Optional Blender sidebar

From the repository root, launch the matching panel for this session.

```sh
blender --disable-autoexec build/classic/result/Workshop.blend --python skills/blender-parts/scripts/panel.py
```

Press **N** in the 3D viewport and open **Parts**. Choose a part, use **Isolate** to edit it, then **Check fit** and **Assemble**. Use **Try a finish** to make a material variant of the selected part. The node graph still works when the panel is closed.

The skill and example code are available under the [MIT license](LICENSE). Created by [9Lumen Studios](https://www.youtube.com/@9lumenstudios).
