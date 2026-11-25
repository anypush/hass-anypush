"""Fixtures for the anypush tests.

The tokens here are synthetic and obviously fake: never put a real channel
address in a test.
"""

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.anypush.api import channel_id
from custom_components.anypush.const import CONF_TOKEN, DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

FAKE_TOKEN = "fake" * 6  # 24 characters of [a-z2-7]
OTHER_FAKE_TOKEN = "test" * 7  # 28 characters of [a-z2-7]
FAKE_ADDRESS = f"https://anypush.app/h/{FAKE_TOKEN}"
CHANNEL_URL = FAKE_ADDRESS
ENTITY_ID = "notify.front_door"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load custom_components/anypush in every test."""


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """Return a config entry for the fake channel."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Front door",
        data={CONF_TOKEN: FAKE_TOKEN},
        unique_id=channel_id(FAKE_TOKEN),
    )


@pytest.fixture
async def init_integration(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> MockConfigEntry:
    """Set up the integration with the fake channel.

    Depends on aioclient_mock so the shared session is the mocked one.
    """
    mock_config_entry.add_to_hass(hass)
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()
    return mock_config_entry
