"""Static checks on the integration's metadata files."""

import json
from pathlib import Path
import re
import struct

import yaml

from custom_components.anypush.const import DOMAIN, TOKEN_PATTERN, VERSION
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from .conftest import FAKE_TOKEN, OTHER_FAKE_TOKEN

ROOT = Path(__file__).parent.parent
INTEGRATION = ROOT / "custom_components" / DOMAIN


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_manifest() -> None:
    """The manifest has the keys HACS and Home Assistant require."""
    manifest = _json(INTEGRATION / "manifest.json")
    assert manifest["domain"] == DOMAIN
    assert manifest["name"] == "anypush"
    assert manifest["version"] == VERSION
    assert manifest["config_flow"] is True
    assert manifest["iot_class"] == "cloud_push"
    assert manifest["integration_type"] == "service"
    assert manifest["codeowners"] == ["@anypush"]
    assert manifest["documentation"].startswith(
        "https://github.com/anypush/hass-anypush"
    )
    assert manifest["issue_tracker"].startswith(
        "https://github.com/anypush/hass-anypush"
    )
    assert manifest.get("requirements", []) == []
    # hassfest: domain and name first, then the other keys sorted.
    keys = list(manifest)
    assert keys[:2] == ["domain", "name"]
    assert keys[2:] == sorted(keys[2:])


def test_hacs_json() -> None:
    """hacs.json names the integration and the tested Home Assistant version."""
    hacs = _json(ROOT / "hacs.json")
    assert hacs["name"] == "anypush"
    assert hacs["render_readme"] is True
    assert hacs["homeassistant"] == "2026.10.0"
    assert set(hacs) <= {
        "name",
        "content_in_root",
        "country",
        "filename",
        "hacs",
        "hide_default_branch",
        "homeassistant",
        "persistent_directory",
        "render_readme",
        "zip_release",
    }


def test_translations_match_strings() -> None:
    """translations/en.json is a copy of strings.json."""
    assert _json(INTEGRATION / "strings.json") == _json(
        INTEGRATION / "translations" / "en.json"
    )


async def test_services_described(hass: HomeAssistant) -> None:
    """Every registered action and field has text and an icon."""
    services = yaml.safe_load((INTEGRATION / "services.yaml").read_text())
    strings = _json(INTEGRATION / "strings.json")
    icons = _json(INTEGRATION / "icons.json")

    assert await async_setup_component(hass, DOMAIN, {})
    assert set(hass.services.async_services_for_domain(DOMAIN)) == set(services)

    for name, spec in services.items():
        text = strings["services"][name]
        assert text["name"]
        assert text["description"]
        assert set(text["fields"]) == set(spec["fields"])
        for field in text["fields"].values():
            assert field["name"]
            assert field["description"]
        assert icons["services"][name]["service"].startswith("mdi:")

    priority = services["send"]["fields"]["priority"]["selector"]["select"]
    labels = strings["selector"][priority["translation_key"]]["options"]
    assert set(labels) == set(priority["options"])


def test_exception_keys_exist() -> None:
    """Every translation key the code raises has a message."""
    exceptions = _json(INTEGRATION / "strings.json")["exceptions"]
    source = (INTEGRATION / "api.py").read_text()
    keys = set(re.findall(r'translation_key="([a-z_]+)"', source))
    keys |= {f"{key}_retry_after" for key in ("rate_limited", "unavailable")}
    assert keys
    assert keys <= set(exceptions)


def test_no_urls_in_translations() -> None:
    """Translations carry no links (Home Assistant wants placeholders)."""
    text = (INTEGRATION / "strings.json").read_text()
    assert "http://" not in text
    assert "https://" not in text


def _png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


def test_brand_images() -> None:
    """The brand folder has the icon at the sizes Home Assistant asks for."""
    brand = INTEGRATION / "brand"
    assert _png_size(brand / "icon.png") == (256, 256)
    assert _png_size(brand / "icon@2x.png") == (512, 512)


def test_no_real_channel_address_in_repo() -> None:
    """Only the documented placeholder or obviously fake tokens appear."""
    address = re.compile(rf"anypush\.app/h/({TOKEN_PATTERN})")
    allowed = {FAKE_TOKEN, OTHER_FAKE_TOKEN}
    for path in ROOT.rglob("*"):
        if (
            not path.is_file()
            or ".venv" in path.parts
            or ".git" in path.parts
            or "__pycache__" in path.parts
            or ".pytest_cache" in path.parts
            or path.suffix == ".png"
        ):
            continue
        # Binary leftovers of a local run (.coverage) hold no address as text; read what decodes.
        text = path.read_bytes().decode("utf-8", errors="ignore")
        for token in address.findall(text):
            assert token in allowed, f"channel address in {path.relative_to(ROOT)}"
