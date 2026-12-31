from hashlib import sha256
from pathlib import Path
import xml.etree.ElementTree as ET

from dgkn_code.config import VERSION

ROOT = Path(__file__).resolve().parents[1]


def test_release_badge():
    badge = ET.parse(ROOT / "docs/readme/version.svg").getroot()
    assert badge.attrib["aria-label"] == f"Version {VERSION}"
    assert badge.find("{*}text").text == f"v{VERSION}"
    assert f'version = "{VERSION}"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'src="docs/readme/version.svg?v=' in (ROOT / "README.md").read_text(encoding="utf-8")


def test_badge_cache_keys():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for path in (ROOT / "docs/readme").glob("*.svg"):
        key = sha256(path.read_text(encoding="utf-8").encode("utf-8")).hexdigest()[:12]
        assert readme.count(f'src="docs/readme/{path.name}?v={key}"') == 1, path.name


def test_single_dashboard():
    """Keep the horse banner above the badges and the single dashboard."""
    import re
    from PIL import Image

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"dgkn Code v{VERSION}" in readme
    assert f'alt="Version {VERSION}"' in readme
    shots = ROOT / "docs/screenshots"
    cover = ROOT / "docs/readme/cover.png"
    key = sha256(cover.read_bytes()).hexdigest()[:12]
    assert readme.splitlines()[0].endswith(f"](docs/readme/cover.png?v={key})")
    assert readme.count("docs/readme/cover.png") == 1
    assert readme.index("docs/readme/version.svg") < readme.index("docs/screenshots/main.png")
    with Image.open(cover) as banner:
        assert banner.size == (1800, 510)
        banner.verify()
    assert re.findall(r"\(docs/screenshots/([^?)]+)\?v=([^)]+)\)", readme) == [("main.png", VERSION)]
    with Image.open(shots / "main.png") as image:
        assert image.width >= 1800 and image.height >= 1200
        image.verify()


def test_badges_and_destinations():
    import re

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    headings = {re.sub(r"[^\w -]", "", line.lower()).replace(" ", "-")
                for line in re.findall(r"^#+ (.+)$", readme, re.M)}
    badges = re.findall(r'<a href="([^"]+)"><img src="(docs/readme/[^"?]+\.svg)\?v=[a-f0-9]{12}" height="24" alt="([^"]+)">', readme)
    assert {src for _, src, _ in badges} == {
        p.relative_to(ROOT).as_posix() for p in (ROOT / "docs/readme").glob("*.svg") if p.stem != "version"
    }
    for target, src, label in badges:
        svg = ET.parse(ROOT / src).getroot()
        assert svg.attrib["aria-label"] == label
        if target.startswith("#"):
            assert target[1:] in headings, target
        else:
            assert (ROOT / target).is_file()


def test_distribution_identity():
    metadata = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'name = "dgkn-code"' in metadata
    assert 'dgkn = "dgkn_code.terminal:main"' in metadata
    assert 'license = "LicenseRef-DGKN-Name-Preservation-1.0"' in metadata
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert license_text.startswith("DGKN Name Preservation License 1.0")
    assert '"dgkn-code"' in license_text and '"dgkn"' in license_text
