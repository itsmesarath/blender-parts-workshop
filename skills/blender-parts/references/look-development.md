# Finishing a part by eye

Start from the intended style and a real viewing angle. Compare one edit at a time under locked lights. Match what the eye sees before adding microdetail.

## Find the cause

| What you see | First test | Corrective action |
| --- | --- | --- |
| A dent or changing silhouette in clay | Look along the contour from both ends. Check the original scan, wireframe and cross-sections. | Preserve fit boundaries, rebuild a sparse guide surface and sample it evenly. A texture cannot correct a silhouette. |
| A strip reflection breaks with textures disabled | Check reflection bands, split normals, winding, hard breaks, duplicate skins and the triangulated export. | Repair the inconsistent edge or normals. Keep manufactured creases sharp. A direction change can be intentional at an actual panel gap. |
| Reflection bands are clean while paint looks sandy | Compare with normal strength near zero on an alternate. Then examine roughness separately. | Calibrate actual grain size, normal orientation, compression and roughness contrast. Reintroduce relief just until visible in close-up. |
| A logo reads backwards or becomes a smear | View both sides and inspect UVs on the actual material faces. | Give letters independent orientation. Unfold vertical end caps. Watch the final mip levels, gutter and edge bleed. |
| Adjacent panels look like unrelated materials | Compare the same physical feature, projected scale, density, direction and roughness. | Match texels per metre where the motif crosses a seam. Isolate small hero markings when they need extra space. |
| The hero looks strong while the distance view turns into noise | Toggle grayscale and step back to final pixel size. | Separate masses in value. Keep one broad motif. Remove distracting highlights or repeated detail that shimmers. |
| Blender looks right while the engine looks flat | Reimport the GLB and isolate a single channel. | Check sRGB decoding, normal convention, UV index, tangent sign, roughness versus gloss and renderer support for coat or transmission. |

## Shape and highlights

1. Name the visible defect, contact edges, pivot and allowed deviation. Use a short note such as “keep the windshield seal, remove the mid-screen kink, preserve the roof opening”. Save the original silhouette and matching close-up.
2. **Glass and smooth panels**. Establish the section curves first. A continuous tangent can still leave a sudden curvature change. Evaluate several reflected bands as they cross the same region. Rebuild a lumpy triangulated patch on measured rails when editing individual vertices becomes unstable. Match the roof, perimeter, corners and gasket to the same guides. Recheck the side view and gaps after shaping.
3. **Hard trim, vents and brackets**. Separate real seams from accidental cracks. Group radii by manufacturing scale. Use short controlled bevels on exposed edges, a smaller tier on machined details, and a normal treatment suited to flat panels. Check non-uniform transforms and bevel clearance against the narrowest gap. Preserve sharp cutouts and panel lines. Avoid a global smooth or weld on an assembly.
4. **Hull, beams, masonry and timber**. Follow the hull curvature, maintain edge returns and consistent rail thickness. Align wood grain to the length of a board. Keep mortar, plank dimensions and fasteners consistent across repeated modules. Place joins on plausible structural boundaries. Check the back, underside, end grain and waterline.

## Color and materials

- Choose a primary hue, structural neutral and a small focal accent. Repeat the accent at functional points. Keep open areas of quiet color. Preserve deliberate stylization, decals and readable number shapes. For a painted reference, distinguish the pigment from highlights, shadows and the grade.
- Check silhouettes and team markings in grayscale. Compare swatches with the source under an ungraded neutral view. Judge the final response under the target lighting. A source hex value will rarely equal the pixel under a lamp.
- Decide what is exposed. Ordinary pigment and lacquer cover metal with a dielectric surface. Exposed metal, rubber, painted panels and glass need visibly different highlight widths. A clear coat adds a second reflection. Use a crisp highlight where it reveals form. Keep enough roughness to read the shape and avoid excessive sparkle.
- For a dark sealed cabin, an opaque glazing proxy can keep the interior hidden. For true transparent glass, handle thickness, IOR, transmission, backfaces, sorting and the destination shader explicitly. Check what is visible through it.
- Treat broad paint zones, mid-scale wear and fine grain separately. Start clean. Put contact polish at handles and access points, sheltered dirt in recesses, salt near spray, rust only on appropriate exposed metals. Avoid baking lighting into ordinary base color, outlining every edge or repeating identical noise on every part.
- Use real-world scale and the screen footprint of the target camera. Compare adjacent stamps and planks, check stretch and direction, then choose the texture size. Preserve intentional mirroring, tile coordinates, trim sheets, lightmaps and palette IDs. Tiny UV areas may encode data. Never “normalize” those blindly.

## Review and handoff

For a close garage shot, follow the highlight from hood to cowl, around the glass and seal, then through the shoulder and rear arch. Inspect mirrors, mounts, wheel contacts, decal boundaries and both flanks. For a game view, check whether the main color and number still read without flicker at speed. Use the actual target renderer to assess compression, shadows and motion.

Record a small set of before and after frames plus the exported result. State the changed design, what remained intact, any UV or renderer caveats and what still needs human review. Keep neutral evidence separate from a graded promotional image.
