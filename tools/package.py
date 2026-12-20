"""Build verified local archives using only an explicit list of public files."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
DOMAIN = "sony_dn1080"
RUNTIME = "custom_components/" + DOMAIN + "/"
VERSION = json.loads((ROOT / RUNTIME / "manifest.json").read_text(encoding="utf-8"))["version"]
ASSETS = (
    "LICENSE",
    "__init__.py", "audio.py", "config_flow.py", "manifest.json", "number.py",
    "brand/icon.png", "brand/icon@2x.png", "translations/en.json", "www/sony-dn1080-remote.js",
)
PUBLIC = (
    "LICENSE",
    ".gitattributes", ".gitignore", ".github/workflows/validate.yaml",
    "CHANGELOG.md", "README.md", "Remote-preview.html", "hacs.json",
    "docs/front-panel.svg", "docs/TESTING.md",
    "examples/dashboard.yaml", "examples/receiver.yaml", "examples/room.yaml",
    "tests/build_preview.py", "tests/controls.js", "tests/core_smoke.py",
    "tests/marketplace_check.py", "tests/preview-template.html",
    "tests/test_audio.py", "tests/test_setup.py", "tests/test_distribution.py",
    "tools/package.py",
)


def save(folder, filename, members):
    """Stable order, timestamps, permissions and checksums. No .git or local config."""
    target = folder / filename
    with ZipFile(target, "w") as archive:
        for name, data in sorted(members.items()):
            info = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(target) as archive:
        if archive.testzip() or archive.namelist() != sorted(members):
            raise ValueError("Archive structure mismatch")
        for name, data in members.items():
            if archive.read(name) != data:
                raise ValueError(f"Checksum mismatch for {name}")
    print(f"Verified {len(members)} files in {filename}")
    return sha256(target.read_bytes()).hexdigest() + "  " + filename


def read(name):
    source = ROOT / name
    if not source.is_file() or source.resolve() != source or not source.stat().st_size:
        raise ValueError(f"Missing, empty or linked file {name}")
    if source.suffix == ".png":
        return source.read_bytes()
    return source.read_text(encoding="utf-8").encode("utf-8")


def build(destination):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", VERSION):
        raise ValueError("Invalid release version")
    component = {RUNTIME + file: read(RUNTIME + file) for file in ASSETS}
    source = {name: read(name) for name in PUBLIC} | component
    card = component[RUNTIME + "www/sony-dn1080-remote.js"]
    if source["tests/preview-template.html"].replace(b"@CARD@", card) != source["Remote-preview.html"]:
        raise ValueError("Rebuild the standalone preview before packaging")
    if VERSION.encode() not in card.splitlines()[0]:
        raise ValueError("Card and manifest versions differ")
    destination.mkdir(parents=True, exist_ok=True)
    prefix = f"home-assistant-sony-str-dn1080-{VERSION}/"
    hashes = [
        save(destination, f"Sony-STR-DN1080-{VERSION}.zip", {prefix + k: v for k, v in source.items()}),
        save(destination, f"Sony-STR-DN1080-{VERSION}-manual.zip", component),
    ]
    (destination / "SHA256SUMS.txt").write_text("\n".join(hashes) + "\n", encoding="ascii", newline="\n")


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist")
