"""Tests for the anypush.send and anypush.heartbeat actions."""

import probatio
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.anypush.const import DOMAIN
from homeassistant.const import STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.setup import async_setup_component

from .conftest import CHANNEL_URL, ENTITY_ID, FAKE_TOKEN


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
    assert headers["User-Agent"] == "anypush-hass/0.2.0"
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
    assert headers["User-Agent"] == "anypush-hass/0.2.0"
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


async def test_send_with_ring_and_picture(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """anypush.send posts ring and picture only when they are set."""
    aioclient_mock.post(CHANNEL_URL, status=202, json={"id": 8, "duplicate": False})

    await hass.services.async_call(
        DOMAIN,
        "send",
        {
            "entity_id": ENTITY_ID,
            "message": "Someone is at the door",
            "ring": True,
            "image": "https://example.com/snapshots/door.png",
        },
        blocking=True,
    )

    _, _, data, _ = aioclient_mock.mock_calls[0]
    assert data == {
        "message": "Someone is at the door",
        "ring": True,
        "image": "https://example.com/snapshots/door.png",
    }


async def test_ask_waits_and_returns_the_answer(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """anypush.ask posts the question and returns the person's answer."""
    aioclient_mock.post(
        CHANNEL_URL,
        status=200,
        json={
            "id": 11,
            "answer": "Open",
            "timed_out": False,
            # The status address holds the channel token: it must not come back.
            "status_url": f"{CHANNEL_URL}/messages/11",
            "ask": {"status": "answered", "answer": "Open"},
        },
    )

    response = await hass.services.async_call(
        DOMAIN,
        "ask",
        {
            "entity_id": ENTITY_ID,
            "message": "Open the garage door?",
            "choices": ["Open", "Leave it"],
            "default": "Leave it",
            "expires": "30m",
            "wait": 120,
        },
        blocking=True,
        return_response=True,
    )

    assert response == {
        ENTITY_ID: {"id": 11, "answer": "Open", "timed_out": False, "status": "answered", "answered_via": None}
    }
    assert "status_url" not in str(response)
    _, url, data, _ = aioclient_mock.mock_calls[0]
    assert str(url) == CHANNEL_URL
    assert data == {
        "message": "Open the garage door?",
        "ask": {
            "choices": ["Open", "Leave it"],
            "default": "Leave it",
            "expires": "30m",
            "wait": 120,
        },
    }


async def test_ask_that_nobody_answered(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """A wait that runs out returns no answer and timed_out."""
    aioclient_mock.post(
        CHANNEL_URL,
        status=200,
        json={"id": 12, "timed_out": True, "ask": {"status": "waiting"}},
    )

    response = await hass.services.async_call(
        DOMAIN,
        "ask",
        {"entity_id": ENTITY_ID, "message": "Home?", "choices": ["Yes", "No"], "wait": 5},
        blocking=True,
        return_response=True,
    )

    assert response[ENTITY_ID] == {
        "id": 12,
        "answer": None,
        "timed_out": True,
        "status": "waiting",
        "answered_via": None,
    }


async def test_ask_without_a_wait_returns_at_once(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """With no wait the question is sent and the answer stays on the phone."""
    aioclient_mock.post(CHANNEL_URL, status=202, json={"id": 13, "duplicate": False})

    await hass.services.async_call(
        DOMAIN,
        "ask",
        {"entity_id": ENTITY_ID, "message": "Tell me anything", "reply": True},
        blocking=True,
    )

    _, _, data, _ = aioclient_mock.mock_calls[0]
    assert data == {"message": "Tell me anything", "ask": {"reply": True}}


@pytest.mark.parametrize(
    "fields",
    [
        {"message": "Open?"},
        {"message": "Open?", "default": "Open", "choices": ["Close", "Leave"]},
    ],
)
async def test_ask_refuses_an_unanswerable_question(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    fields: dict,
) -> None:
    """No answers, or a default that is none of them, is refused before sending."""
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "ask", {"entity_id": ENTITY_ID, **fields}, blocking=True
        )
    assert aioclient_mock.call_count == 0


@pytest.mark.parametrize(
    "choices", [["Only one"], [f"a{i}" for i in range(9)], ["x" * 33, "ok"]]
)
async def test_ask_schema_limits_the_choices(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    choices: list[str],
) -> None:
    """2 to 8 answers of at most 32 characters."""
    with pytest.raises(probatio.Invalid):
        await hass.services.async_call(
            DOMAIN,
            "ask",
            {"entity_id": ENTITY_ID, "message": "Q?", "choices": choices},
            blocking=True,
        )


async def test_ask_that_times_out_says_the_question_may_be_open(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """A held request that times out has its own error, not the 10 second one."""
    aioclient_mock.post(CHANNEL_URL, exc=TimeoutError)

    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            DOMAIN,
            "ask",
            {"entity_id": ENTITY_ID, "message": "Q?", "reply": True, "wait": 60},
            blocking=True,
        )
    assert err.value.translation_key == "ask_timeout"
    assert FAKE_TOKEN not in str(err.value)


async def test_ask_whose_wait_ran_out_with_a_default_says_so(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """The default answers when the wait runs out, and answered_via says it was a timer."""
    aioclient_mock.post(
        CHANNEL_URL,
        status=200,
        json={
            "id": 14,
            "answer": "Leave it",
            "timed_out": True,
            "ask": {"status": "expired", "answered_via": "default"},
        },
    )

    response = await hass.services.async_call(
        DOMAIN,
        "ask",
        {
            "entity_id": ENTITY_ID,
            "message": "Open?",
            "choices": ["Open", "Leave it"],
            "default": "Leave it",
            "wait": 5,
        },
        blocking=True,
        return_response=True,
    )

    assert response[ENTITY_ID] == {
        "id": 14,
        "answer": "Leave it",
        "timed_out": True,
        "status": "expired",
        "answered_via": "default",
    }
