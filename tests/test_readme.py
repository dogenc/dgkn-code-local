from pathlib import Path
import xml.etree.ElementTree as ET

from dgkn_code.config import VERSION

ROOT = Path(__file__).resolve().parents[1]


def test_release_badge():
    badge = ET.parse(ROOT / "docs/readme/version.svg").getroot()
    assert badge.attrib["aria-label"] == f"Version {VERSION}"
    assert badge.find("{*}text").text == f"v{VERSION}"
    assert f'version = "{VERSION}"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'src="docs/readme/version.svg"' in (ROOT / "README.md").read_text(encoding="utf-8")


def test_release_gallery():
    """Catch stale screenshot URLs and unreferenced captures at release time."""
    import re
    from PIL import Image

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"dgkn Code v{VERSION}" in readme
    assert f'alt="Version {VERSION}"' in readme
    shots = ROOT / "docs/screenshots"
    expected = {p.name for p in shots.glob("*.png")} - {"header.png"}
    expected.add("dgkn-Code.gif")
    links = re.findall(r"\(docs/screenshots/([^?)]+)(?:\?v=([^)]+))?\)", readme)
    assert {name for name, _ in links} == expected
    for name, version in links:
        assert version == VERSION
        with Image.open(shots / name) as image:
            assert image.width >= 900
            if name.endswith(".gif"):
                assert image.is_animated
            image.verify()
