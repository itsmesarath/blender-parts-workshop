# Vehicle glass in Parts Workshop

Use this workflow for a static car whose glass looks rough in a close garage shot. A fair panel, an accurate opening and a believable reflection are separate checks. The editable result is a copy. The donor remains intact.

## Measure the real opening

1. Save one static Parts Workshop assembly in metres. Verify that one Blender unit is one metre. Record its origin, axes, wheel positions, sockets, weapons, paint, glazing, trim, opening boundaries and reference hashes. Use the existing split or assemble commands for raw GLBs. Leave active rigs and skinning in their authoring pipeline.
2. Capture the original under a long strip and in the actual garage. Record lens, distance, turntable angle, livery, renderer and lights. Inspect the roof header, cowl, A pillar rake and shoulder line in profile. Check the visible width at near and far pillars from three-quarter views. Mark side-window lean, rear termination, armored bars and wiper sweep.
3. Pick a continuous grid over the usable pane. Measure at least three equally spaced cross sections from header to cowl. Add stations where the roof or lower corner changes curvature. Reject isolated dents and bright chrome when estimating the underlying sheet. Preserve the opening and confirm the shape under a moving highlight. Save the original measurements with the car.
4. Use a dark opaque insert for a fused shell with an opaque cabin. The project shader can simulate cabin depth. For a see-through cabin, start with a clean aperture and an actual interior. The independent cut below is a separate editable study of the measured blank. It does not remove any part of the production car.

## Build a copy

Open a saved Workshop file with the optional Parts sidebar. Click **Fit glass copy…** and choose a UTF-8 JSON profile. The operator reads the last saved file in a separate offline Blender process. It requires a saved, clean scene and makes a free sibling folder such as `Roof-Glass-01`. Open the resulting `Fitted.blend`. The console equivalent works from the skill folder.

```text
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 --python scripts/glazing.py -- Car.blend measured.json Output
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 --python scripts/glass_review.py -- Output Review --index 0 --strips 1440
```

Choose new output folders. Read `Fit.json` before using a result. The JSON is written only after the saved file reopens, all referenced file textures resolve and the source digest still matches. Leave any incomplete folder for diagnosis. An existing output is never reused. A reviewed fit and its GLB form a pair. Rebuild them if the measured surfaces change.

### Profile fields

[Example](../assets/pane-example.json) uses the test suite’s flat one-metre-high sheet. Its dimensions are intentionally simple. A different body needs measured values.

| Field | Meaning |
| --- | --- |
| `backing` | Exact active Workshop part labels to include in body ray tests. Include adjoining paint, trim and guard meshes. |
| `source_sha256` | Optional SHA-256 of the specific input blend. Use this for project assets to catch a changed donor. |
| `max_exterior_triangles` | Optional positive integer limit for the insert alone. The closed editable parts have more faces. |
| `panes` | One to twelve pane definitions. Choose a unique short `name` and a `position` of `front`, `side` or `rear`. |
| `origin_mm`, `basis` | Car-space origin and three orthonormal, right-handed local axes in world coordinates. Default axes are +X forward, +Y across, +Z up. Use opposing, right-handed frames for opposite doors. |
| `rows_mm` | Three to 64 stations in local millimetres. Each row is `[x, z, halfWidth, dx2, dz2, dz4]`. Move from roof towards cowl. |
| `drift_mm` | Optional `[xSlope, centerY, zSlope]` per row. Allows asymmetric glass and sloping side apertures. |
| `grid` | Interior column and row subdivisions followed by subdivisions per rounded end. Defaults to `[24,10,3]`. Check the silhouette at close range. |
| `corner_mm`, `lift_mm`, `thickness_mm` | Corner radius, outward normal offset and inward laminate thickness. Fit to the measured surface and inspect the near edge in profile. |
| `seal_mm`, `bezel_mm` | Rubber and metal widths. Both start on the preceding part’s actual contact loop. The skirts enter the donor to hide uneven cut edges. |
| `limits_mm` | Required positive minimum and maximum clearance between the visible pane and the measured backing. Reject a floating or embedded pane. |
| `guards_mm` | Only for a known grille or armored window. Use `[maximumProjectionMM, minimumBackedFraction, maximumTransitionFraction]`. Only the first field is a distance. Verify the covered areas in images. |
| `tint` | Three linear RGB values for the Blender preview. The engine material is independent. |
| `rails` | Optional closed section lofts for channels, parked blades, pivots or a cowl. Each supplies a unique `name`, a `finish` and `sections_mm`. |

For a normalized span coordinate `s` from −1 to +1, the surface at a station uses the following local coordinates. Interpolation between stations has continuous first derivatives.

```text
X = x + xSlope*s + dx2*s²
Y = centerY + halfWidth*s
Z = z + zSlope*s + dz2*s² + dz4*s⁴
```

The cross product of the header-to-cowl tangent and the across-pane tangent points outward. Test the basis on a small measured patch. Keep the header free of an interior roll cage, keep the wiper mechanism clear, and check the whole door arc separately for moving parts.

For a rail, each section is a ring of at least three world-space `[x,y,z]` points in millimetres. Order points consistently with the section normal along the path. Do not duplicate the closing point. Keep ring sizes equal. The supported finishes are `rubber`, `reveal`, `cowl`, `blade` and `arm`. Closed volumes and edge continuity are checked per part. Attachment contacts and animation clearance need visual or rig-specific checks.

## Read the checks

- **Fitted.blend** keeps the original parts and adds separate Object Info branches to the existing Geometry Nodes assembly. **Explode** still works. Verify fit at zero. Use the Parts panel to inspect an individual window, gasket, reveal or mechanism.
- **Fit.json** includes stock and revised bounds, station landmarks and panel pitch, edge contact, volume, triangle counts, sampled clearance, source revision and GLB digest. The front grid checks every vertex and the four possible triangle centroids for each quad. Clearance is a sampled distance along the surface normal. These measurements do not certify every point on a continuous surface.
- **Glazing.glb** is a one-section, exterior-only preview component at the donor origin. It has no body, collision, rig or production LODs. UV0 U bands select the surface. The pane occupies 0–1, rubber 2–3, reveal 4–5, cowl 6–7, blade 8–9, arm 10–11, side glass 12–13 and rear glass 14–15. The pane V coordinate goes from header 0 to cowl 1 in glTF. Assign the corresponding project shader. A generic viewer shows only the fallback material.
- **Inspection.json** records actual GLB re-import, material zones and a second measurement on the independent cut. **Aperture.blend** contains a separate frame, the piece cut out of that very shell and a projected rubber gasket. The generated study blank has an inspection margin around the measured pane. Use the same triangulation before solidifying and both Boolean operations. The tool removes near-collinear cutter points and welds only the disposable cut at 0.02 mm.
- **01-Fitted.png** and **02-StripCheck.png** use the same camera and light rig on the isolated pane with a neutral gloss override for the second frame. Inspect continuity, the gasket, corners and highlight width. The override stays in the review process. A bright moving streak can still kink in a game because of compressed normals. For that case differentiate the measured sheet in the engine material and retain the mesh shape.
- In the presence of guards, review the first hits, transition count and shallow hits separately. A second ray can find the backing under a detached louver. The reported minimum covers accepted measurements only. Hidden areas and contacts at the edges of real bars require close-up review. Never use the guard option to hide an obstructed windshield.
- Capture the real car with the insert off, on and off again on the same turntable. Include the far side and rear. Verify the old mesh, material overrides and geometry return. Compare mobile renderer images separately. Physical phones still need performance, shader, motion and thermal checks before a rollout.

## Integrated sources

- [Story91’s vehicle assembly guidance](https://github.com/Story91/blender-car-modeling-skill/blob/68434a86bcf56087f772877bb9390385a547aef1/skills/blender-car-modeling/references/vehicle-assemblies.md) supplies the profile and cross-section checks. Its [finish inspector](https://github.com/Story91/blender-car-modeling-skill/blob/68434a86bcf56087f772877bb9390385a547aef1/skills/blender-car-modeling/scripts/inspect_finish.py) informs the independent strip-light comparison and material override.
- [Blender Engineering Asset](https://github.com/scollis/ai-skills/blob/9a385b9f4db3fd72bfb3f9e0dfc5a8fb9a94ec6b/skills/blender/blender-engineering-asset/SKILL.md) supplies the conformal sampling technique. The Workshop computes the curved surface at each grid point, offsets it along the local normal and measures the generated geometry.
- [zstack Vehicle](https://github.com/duolahypercho/zstack/blob/74f7786e9931b9ced858a0e2df880f23e4c2430e/skills/vehicle/SKILL.md) supplies the shared-shell method. The review adapts the [opening routines](https://github.com/duolahypercho/zstack/blob/74f7786e9931b9ced858a0e2df880f23e4c2430e/skills/vehicle/blender/panels.py) and [mesh helpers](https://github.com/duolahypercho/zstack/blob/74f7786e9931b9ced858a0e2df880f23e4c2430e/skills/vehicle/blender/common.py) for a new, triangulated inspection blank. Production inserts use shared contact loops and an explicit gasket profile.

The [MIT notices](../notices/vehicle-glass.txt) travel with these adaptations. The tools run locally without fetching upstream instructions, credentials or services.
