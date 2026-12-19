"""Reproduce the Kestrel 09 workshop in a new directory."""
import argparse
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
WORKSHOP = HERE.parent / "skills/blender-parts/scripts/workshop.py"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", default="blender", help="Path to Blender 5.3")
    parser.add_argument("--out", type=Path, default=Path("build"))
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
    run(HERE / "kestrel.py", source)
    run(WORKSHOP, "inspect", source, "--by", "groups", "--out", root / "inspection")
    run(WORKSHOP, "split", source, "--by", "groups", "--out", stage)
    run(HERE / "wrap.py", stage / "Workshop.blend", painted)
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
    print("Verified", result / "Assembled.glb", obj["triangles"], "triangles")


if __name__ == "__main__":
    main()
