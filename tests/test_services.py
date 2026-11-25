"""Tests for the anypush.send and anypush.heartbeat actions."""

import probatio
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.anypush.const import DOMAIN
from homeassistant.const import STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.setup import async_setup_component

from .conftest import CHANNEL_URL, ENTITY_ID


async def test_actions_registered_without_entries(hass: HomeAssistant) -> None:
    """The actions exist even before a channel is added."""
    assert await async_setup_component(hass, DOMAIN, {})
    assert hass.services.has_service(DOMAIN, "send")
    assert hass.services.has_service(DOMAIN, "heartbeat")


async def test_send_with_priority_and_url(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """anypush.send posts title, priority and tap link, and records the send."""
    aioclient_mock.post(CHANNEL_URL, status=202, json={"id": 7, "duplicate": False})

    await hass.services.async_call(
        DOMAIN,
        "send",
        {
            "entity_id": ENTITY_ID,
            "message": "Backup failed on nas",
            "title": "nightly-backup",
            "priority": "high",
            "url": "https://example.com/logs/42",
        },
        blocking=True,
    )

    assert aioclient_mock.call_count == 1
    method, url, data, headers = aioclient_mock.mock_calls[0]
    assert method.upper() == "POST"
    assert str(url) == CHANNEL_URL
    assert data == {
        "message": "Backup failed on nas",
        "title": "nightly-backup",
        "priority": "high",
        "url": "https://example.com/logs/42",
    }
    assert headers["User-Agent"] == "anypush-hass/0.1.0"
    state = hass.states.get(ENTITY_ID)
    assert state is not None
    assert state.state != STATE_UNKNOWN


async def test_send_message_only(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """Optional fields that are not given are not sent."""
    aioclient_mock.post(CHANNEL_URL, status=202, json={"id": 8})

    await hass.services.async_call(
        DOMAIN, "send", {"entity_id": ENTITY_ID, "message": "Hi"}, blocking=True
    )

    _, _, data, _ = aioclient_mock.mock_calls[0]
    assert data == {"message": "Hi"}


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"message": ""},
        {"message": "x" * 4097},
        {"message": "Hi", "title": "t" * 257},
        {"message": "Hi", "priority": "urgent"},
        {"message": "Hi", "priority": "5"},
        {"message": "Hi", "url": "ftp://example.com/file"},
        {"message": "Hi", "url": "not a link"},
    ],
    ids=[
        "no-message",
        "empty-message",
        "long-message",
        "long-title",
        "bad-priority",
        "number-priority",
        "ftp-url",
        "bad-url",
    ],
)
async def test_send_invalid_fields(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    data: dict[str, str],
) -> None:
    """Wrong fields are refused before anything is sent."""
    with pytest.raises(probatio.Invalid):
        await hass.services.async_call(
            DOMAIN, "send", {"entity_id": ENTITY_ID, **data}, blocking=True
        )
    assert aioclient_mock.call_count == 0


@pytest.mark.parametrize(
    ("status", "path"), [(None, "0"), (0, "0"), (3, "3"), (255, "255")]
)
async def test_heartbeat(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    status: int | None,
    path: str,
) -> None:
    """anypush.heartbeat posts to <channel>/<status>, 0 by default, no body."""
    aioclient_mock.post(f"{CHANNEL_URL}/{path}", status=202, json={})
    data: dict[str, object] = {"config_entry_id": init_integration.entry_id}
    if status is not None:
        data["status"] = status

    await hass.services.async_call(DOMAIN, "heartbeat", data, blocking=True)

    assert aioclient_mock.call_count == 1
    method, url, body, headers = aioclient_mock.mock_calls[0]
    assert method.upper() == "POST"
    assert str(url) == f"{CHANNEL_URL}/{path}"
    assert body is None
    assert headers["User-Agent"] == "anypush-hass/0.1.0"
    # A heartbeat is not a notification sent by Home Assistant.
    state = hass.states.get(ENTITY_ID)
    assert state is not None
    assert state.state == STATE_UNKNOWN


@pytest.mark.parametrize("status", [-1, 256, "abc"])
async def test_heartbeat_invalid_status(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    status: object,
) -> None:
    """A status outside 0 to 255 is refused."""
    with pytest.raises(probatio.Invalid):
        await hass.services.async_call(
            DOMAIN,
            "heartbeat",
            {"config_entry_id": init_integration.entry_id, "status": status},
            blocking=True,
        )
    assert aioclient_mock.call_count == 0


async def test_heartbeat_requires_channel(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """The channel must be given."""
    with pytest.raises(probatio.Invalid):
        await hass.services.async_call(DOMAIN, "heartbeat", {}, blocking=True)


async def test_heartbeat_unknown_channel(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """An unknown config entry is a clear validation error."""
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            "heartbeat",
            {"config_entry_id": "not-an-entry"},
            blocking=True,
        )
    assert aioclient_mock.call_count == 0


async def test_heartbeat_unloaded_channel(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """An unloaded channel is a clear validation error."""
    await hass.config_entries.async_unload(init_integration.entry_id)
    await hass.async_block_till_done()
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            "heartbeat",
            {"config_entry_id": init_integration.entry_id},
            blocking=True,
        )
    assert aioclient_mock.call_count == 0
