"""Reproduce the Kestrel 09 workshop in a new directory."""
import argparse
import json
from pathlib import Path
import subprocess
import struct

HERE = Path(__file__).resolve().parent
WORKSHOP = HERE.parent / "skills/blender-parts/scripts/workshop.py"


def verify_materials(path, viridian=False):
    """Check the first GLB chunk. Render separately to assess the artwork."""
    with path.open('rb') as stream:
        magic, version, _, size, kind = struct.unpack('<4sIII4s', stream.read(20))
        if (magic, version, kind) != (b'glTF', 2, b'JSON'):
            raise ValueError('Expected a GLB 2.0 JSON chunk')
        data = json.loads(stream.read(size))
    mapped = set()
    for primitive in data['meshes'][0]['primitives']:
        material = data['materials'][primitive['material']]
        if 'normalTexture' not in material:
            continue
        mapped.add(material['name'].split(' | ')[-1] if viridian else material['name'])
        attrs = primitive['attributes']
        pbr = material['pbrMetallicRoughness']
        if not {'TANGENT', 'TEXCOORD_0'} <= attrs.keys():
            raise ValueError('Missing tangent space')
        for ref in (pbr['baseColorTexture'], pbr['metallicRoughnessTexture'],
                    material['normalTexture']):
            image = data['images'][data['textures'][ref['index']]['source']]
            if 'bufferView' not in image:
                raise ValueError('Expected embedded images')
    if mapped != {'Rubber', 'Bronze', 'Ceramic primer', 'Twill', 'Pearl deck'}:
        raise ValueError(f'Check mapped materials: {mapped}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", default="blender", help="Path to Blender 5.3")
    parser.add_argument("--out", type=Path, default=Path("build"))
    parser.add_argument("--viridian", action="store_true", help="Fair the canopy, loft the mirrors and paint a second livery")
    args = parser.parse_args()
    root = args.out.resolve()
    root.mkdir(exist_ok=False, parents=True)

    def run(script, *params):
        subprocess.run([
            args.blender, "-b", "--factory-startup", "--disable-autoexec",
            "--python-exit-code", "1", "--python", str(script), "--",
            *map(str, params)
        ], check=True)

    source = root / "Kestrel.blend"
    stage = root / "split"
    painted = root / "Wrapped.blend"
    result = root / "result"
    verify = root / "reimport"
    run(HERE / "kestrel.py", source, *(["--fair"] if args.viridian else []))
    run(WORKSHOP, "inspect", source, "--by", "groups", "--out", root / "inspection")
    run(WORKSHOP, "split", source, "--by", "groups", "--out", stage)
    run(HERE / "wrap.py", stage / "Workshop.blend", painted)
    if args.viridian:
        maps = root / "Viridian"
        run(HERE / "viridian.py", maps)
        variant = root / "Finished.blend"
        run(WORKSHOP.with_name("pbr.py"), painted, maps / "finish.json", variant)
        painted = variant
    run(WORKSHOP, "assemble", painted, "--edits", HERE / "edits.json",
        "--glb", "--out", result)
    run(WORKSHOP, "inspect", result / "Assembled.glb", "--by", "objects", "--out", verify)

    def report(folder):
        return json.loads((folder / "Review.json").read_text(encoding="utf-8"))

    assembled = report(result)
    obj, = report(verify)["objects"]
    if len(assembled["pieces"]) != 27 or obj["triangles"] != assembled["triangles"]:
        raise ValueError("Unexpected part or triangle count")
    if len(obj["uv"]) != 1 or any(abs(v-w) > 1e-5
            for a, b in zip(obj["bounds"], assembled["bounds"]) for v, w in zip(a, b)):
        raise ValueError("Check UVs and bounds after import")
    verify_materials(result / "Assembled.glb", args.viridian)
    print("Verified", result / "Assembled.glb", obj["triangles"], "triangles")


if __name__ == "__main__":
    main()
