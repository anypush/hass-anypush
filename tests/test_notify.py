"""Tests for the anypush notify entity and setup."""

import logging

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.anypush.api import channel_id
from custom_components.anypush.const import DOMAIN
from homeassistant.components.notify import DOMAIN as NOTIFY_DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .conftest import CHANNEL_URL, ENTITY_ID, FAKE_TOKEN

ACCEPTED = {
    "id": 1042,
    "duplicate": False,
    "status_url": f"{CHANNEL_URL}/messages/1042",
}


async def test_setup_and_unload(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """One notify entity per channel; identifiers never carry the token."""
    entry = init_integration
    assert entry.state is ConfigEntryState.LOADED

    state = hass.states.get(ENTITY_ID)
    assert state is not None
    assert state.state == STATE_UNKNOWN

    entity = entity_registry.async_get(ENTITY_ID)
    assert entity is not None
    assert entity.unique_id == channel_id(FAKE_TOKEN)
    assert FAKE_TOKEN not in entity.unique_id

    device = device_registry.async_get_device_by_identifier(
        (DOMAIN, channel_id(FAKE_TOKEN)), entry.entry_id
    )
    assert device is not None
    assert device.name == "Front door"
    assert device.configuration_url is None
    assert device.entry_type is dr.DeviceEntryType.SERVICE

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_send_message_with_title(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """notify.send_message posts the message and title as JSON."""
    caplog.set_level(logging.DEBUG)
    aioclient_mock.post(CHANNEL_URL, status=202, json=ACCEPTED)

    await hass.services.async_call(
        NOTIFY_DOMAIN,
        "send_message",
        {"entity_id": ENTITY_ID, "message": "The front door opened", "title": "Home"},
        blocking=True,
    )

    assert aioclient_mock.call_count == 1
    method, url, data, headers = aioclient_mock.mock_calls[0]
    assert method.upper() == "POST"
    assert str(url) == CHANNEL_URL
    assert data == {"message": "The front door opened", "title": "Home"}
    assert headers["User-Agent"] == "anypush-hass/0.1.0"

    state = hass.states.get(ENTITY_ID)
    assert state is not None
    assert state.state != STATE_UNKNOWN  # the time of the last message

    assert "accepted message 1042" in caplog.text
    assert FAKE_TOKEN not in caplog.text


async def test_send_message_without_title(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Without a title, only the message is sent."""
    aioclient_mock.post(CHANNEL_URL, status=202, json=ACCEPTED)

    await hass.services.async_call(
        NOTIFY_DOMAIN,
        "send_message",
        {"entity_id": ENTITY_ID, "message": "Hello"},
        blocking=True,
    )

    _, _, data, _ = aioclient_mock.mock_calls[0]
    assert data == {"message": "Hello"}
