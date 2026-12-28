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
