"""Build the self-contained demo and browser test page without a network connection."""
from pathlib import Path

tests = Path(__file__).resolve().parent
root = tests.parent
source = (root / "custom_components/sony_dn1080/www/sony-dn1080-remote.js").read_text(encoding="utf-8")
template = (tests / "preview-template.html").read_text(encoding="utf-8")
checks = (tests / "controls.js").read_text(encoding="utf-8")
assert template.count("@CARD@") == template.count("//TEST_HOOK") == 1
assert "connect-src 'none'" in template
preview = template.replace("@CARD@", source)
(root / "Remote-preview.html").write_text(preview, encoding="utf-8", newline="\n")
(tests / "controls.html").write_text(
    preview.replace("//TEST_HOOK", checks), encoding="utf-8", newline="\n"
)
