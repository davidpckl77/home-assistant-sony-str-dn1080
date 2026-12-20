"""Local release checks. No Home Assistant or network connection is needed."""
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import sys
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import package

COMPONENT = ROOT / package.RUNTIME
MANIFEST = json.loads((COMPONENT / "manifest.json").read_text(encoding="utf-8"))
CARD = (COMPONENT / "www/sony-dn1080-remote.js").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")


class DistributionTests(unittest.TestCase):
    def test_integration_identity(self):
        meta = json.loads((ROOT / "hacs.json").read_text(encoding="utf-8"))
        self.assertEqual(meta, {"name": MANIFEST["name"], "homeassistant": "2026.11.0"})
        self.assertEqual(MANIFEST["domain"], COMPONENT.name)
        self.assertEqual(set(MANIFEST["dependencies"]), {"frontend", "http"})
        self.assertTrue(MANIFEST["config_flow"])
        self.assertTrue(MANIFEST["codeowners"])
        self.assertEqual(package.read("LICENSE"), package.read(package.RUNTIME+"LICENSE"))
        self.assertEqual(MANIFEST["requirements"], [])
        self.assertTrue(MANIFEST["issue_tracker"].endswith("/issues"))

    def test_version_agreement(self):
        version = package.VERSION
        self.assertRegex(version, r"^\d+\.\d+\.\d+$")
        self.assertIn(f'VERSION = "{version}"', package.read(package.RUNTIME + "__init__.py").decode())
        self.assertIn(version, CARD.splitlines()[0])
        for path in ("README.md", "CHANGELOG.md", "Remote-preview.html"):
            self.assertIn(version, package.read(path).decode(), path)

    def test_all_runtime_files_bundled(self):
        names = {
            p.relative_to(COMPONENT).as_posix() for p in COMPONENT.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts
        }
        self.assertEqual(names, set(package.ASSETS))
        self.assertIn("www/sony-dn1080-remote.js", names)
        self.assertFalse((ROOT / "www/sony-dn1080-remote-1.1.0.js").exists())

    def test_brand_images(self):
        for name, size in (("icon.png", 256), ("icon@2x.png", 512)):
            data = (COMPONENT / "brand" / name).read_bytes()
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack(">2I", data[16:24]), (size, size))
            self.assertEqual(data[25], 6)  # RGBA
            self.assertIn(b"IEND", data[-12:])
        ElementTree.parse(ROOT / "docs/front-panel.svg")

    def test_preview_is_current_and_offline(self):
        template = package.read("tests/preview-template.html").decode()
        demo = package.read("Remote-preview.html").decode()
        self.assertEqual(template.replace("@CARD@", CARD), demo)
        self.assertIn("connect-src 'none'", demo)
        self.assertNotIn("<script src=", demo)
        self.assertNotRegex(CARD, r"\b(fetch|XMLHttpRequest|WebSocket|eval)\s*\(")
        self.assertIn("customElements.get(tag)", CARD)

    def test_local_documentation_links(self):
        for file in ("README.md", "CHANGELOG.md", "docs/TESTING.md"):
            path = ROOT / file
            for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                if link.startswith(("https://", "#")):
                    continue
                dest = (path.parent / link.split("#")[0]).resolve()
                self.assertTrue(dest.is_relative_to(ROOT) and dest.is_file(), link)
        self.assertIn("marketplace_repository/?owner=davidpckl77&repository=home-assistant-sony-str-dn1080&category=integration", README)
        self.assertEqual(README.count("ha-marketplace:exclude-start"), README.count("ha-marketplace:exclude-end"))

    def test_targeted_configuration_only(self):
        for name in ("dashboard", "receiver", "room"):
            contents = package.read("examples/" + name + ".yaml").decode()
            self.assertIn("type: custom:sony-dn1080-remote", contents)
            self.assertIn("entity: media_player.example_receiver", contents)
        self.assertNotIn("http://", CARD)
        self.assertIn("media_player.example_receiver", CARD)

    def test_release_links_match_the_published_project(self):
        owner, slug = MANIFEST["documentation"].split("/")[-2:]
        base = "https://my.home-assistant.io/"
        for action, query in (
            ("marketplace_repository", f"owner={owner}&repository={slug}&category=integration"),
            ("config_flow_start", f"domain={COMPONENT.name}"),
        ):
            link = f"({base}badges/{action}.svg)]({base}redirect/{action}/?{query})"
            self.assertIn(link, README)
        version = package.VERSION
        self.assertIn(f"/releases/tag/{version})", README)
        self.assertIn(f"/releases/download/{version}/Sony-STR-DN1080-{version}-manual.zip)", README)

    def test_reproducible_archives(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            package.build(folder)
            checksum = (folder / "SHA256SUMS.txt").read_bytes()
            package.build(folder)
            self.assertEqual((folder / "SHA256SUMS.txt").read_bytes(), checksum)
            self.assertEqual(len(checksum.splitlines()), 2)
            for line in checksum.decode().splitlines():
                digest, name = line.split()
                archive = folder / name
                self.assertEqual(digest, sha256(archive.read_bytes()).hexdigest())
                with ZipFile(archive) as z:
                    self.assertIsNone(z.testzip())
                    self.assertEqual(len(z.namelist()), len(set(z.namelist())))
                    for item in z.namelist():
                        self.assertFalse(item.startswith("/") or ".." in item.split("/"))
                        self.assertNotIn(".git", item.split("/"))
                        self.assertNotIn("controls.html", item)
                    if name.endswith("-manual.zip"):
                        self.assertEqual(set(z.namelist()), {package.RUNTIME + f for f in package.ASSETS})
                    else:
                        self.assertEqual(len(z.namelist()), len(package.ASSETS) + len(package.PUBLIC))
