"""Build a portable ZIP with a consistent release version in both manifests."""
import argparse
import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent
MANIFESTS = ("plugin.json", ".codex-plugin/plugin.json")


def build(output: Path, run_number: int = 0) -> str:
    manifests = {name: json.loads((ROOT / name).read_text()) for name in MANIFESTS}
    base = manifests["plugin.json"]["version"]
    if not re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", base):
        raise ValueError("Expected a stable SemVer baseline")
    if run_number < 0 or any(m["version"] != base for m in manifests.values()):
        raise ValueError("Manifest versions differ or run number is negative")
    major, minor, patch = map(int, base.split("."))
    version = f"{major}.{minor}.{patch + run_number}"
    output = output.resolve()
    if output.is_relative_to(ROOT):
        raise ValueError("Write ZIP outside the source directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", ZIP_DEFLATED, strict_timestamps=False) as archive:
        for name, manifest in manifests.items():
            manifest["version"] = version
            archive.writestr(name, json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        archive.write(ROOT / "README.md", "README.md")
        for path in sorted((ROOT / "skills").rglob("*")):
            relative = path.relative_to(ROOT)
            if path.is_file() and not any(
                part in {"tests", "__pycache__"} or part.startswith(".")
                for part in relative.parts
            ) and path.suffix != ".pyc":
                archive.write(path, relative.as_posix())
    with ZipFile(output) as archive:
        required = {*MANIFESTS, "skills/wine-menu/SKILL.md",
                    "skills/wine-menu/scripts/deeplink.py",
                    "skills/wine-menu/references/input-contract.md",
                    "skills/wine-menu/references/bottle-labels.md",
                    "skills/wine-menu/agents/openai.yaml"}
        if archive.testzip() or not required.issubset(archive.namelist()):
            raise ValueError("Incomplete or invalid plugin archive")
        for name in MANIFESTS:
            if json.loads(archive.read(name))["version"] != version:
                raise ValueError("Archive manifest version mismatch")
    return version


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--run-number", default=0, type=int)
    args = parser.parse_args()
    print(build(args.output, args.run_number))
