"""Tests for error mapping and for keeping the channel address secret."""

import logging
import traceback
from typing import Any

import aiohttp
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.anypush.const import DOMAIN
from homeassistant.components.notify import DOMAIN as NOTIFY_DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from .conftest import CHANNEL_URL, ENTITY_ID, FAKE_TOKEN

# (mock kwargs, exception class, expected message as Home Assistant renders it:
# it strips the final period of the translated text, before placeholders).
CASES: dict[str, tuple[dict[str, Any], type[HomeAssistantError], str]] = {
    "404": (
        {"status": 404, "json": {"code": "channel_not_found"}},
        HomeAssistantError,
        "anypush has no channel at this address: the channel was deleted in the "
        "app, or the address is wrong. Delete this entry and add the channel "
        "again with its current address",
    ),
    "409": (
        {"status": 409},
        HomeAssistantError,
        "This anypush channel is a check-in channel and does not take this "
        "request (HTTP 409)",
    ),
    "413": (
        {"status": 413},
        ServiceValidationError,
        "The message is too large for anypush: the whole request can be at most 64 KiB",
    ),
    "422": (
        {
            "status": 422,
            "json": {
                "code": "app_message_invalid",
                "message": "The message is required.",
            },
        },
        ServiceValidationError,
        "anypush refused the message: The message is required.",
    ),
    "422-token-in-message": (
        {
            "status": 422,
            "json": {"code": "x", "message": f"Bad url {CHANNEL_URL}/messages/1"},
        },
        ServiceValidationError,
        "anypush refused the message: Bad url https://anypush.app/h/***/messages/1",
    ),
    "422-not-json": (
        {"status": 422, "text": "unprocessable"},
        ServiceValidationError,
        "anypush refused the message: a field is wrong",
    ),
    "422-long-message": (
        {"status": 422, "json": {"message": "y" * 1000}},
        ServiceValidationError,
        "anypush refused the message: " + "y" * 299 + "\u2026",
    ),
    "429-retry-after": (
        {"status": 429, "headers": {"Retry-After": "30"}},
        HomeAssistantError,
        "anypush rate limit reached: at most 60 messages a minute per channel, "
        "and the daily cap of the app. Try again in 30 seconds",
    ),
    "429": (
        {"status": 429},
        HomeAssistantError,
        "anypush rate limit reached: at most 60 messages a minute per channel, "
        "and the daily cap of the app. Try again later",
    ),
    "503-retry-after": (
        {"status": 503, "headers": {"Retry-After": "5"}},
        HomeAssistantError,
        "anypush is briefly unavailable. Try again in 5 seconds",
    ),
    "503": (
        {"status": 503},
        HomeAssistantError,
        "anypush is briefly unavailable. Try again later",
    ),
    "500": (
        {"status": 500},
        HomeAssistantError,
        "anypush answered with an unexpected HTTP status 500",
    ),
    "301": (
        {"status": 301, "headers": {"Location": "https://example.com/"}},
        HomeAssistantError,
        "anypush answered with an unexpected HTTP status 301",
    ),
    "timeout": (
        {"exc": TimeoutError()},
        HomeAssistantError,
        "anypush did not answer within 10 seconds. The message may not have been sent",
    ),
    "client-error-with-url": (
        {"exc": aiohttp.ClientConnectionError(f"Cannot connect to {CHANNEL_URL}")},
        HomeAssistantError,
        "Could not reach anypush (ClientConnectionError)",
    ),
}


def _assert_secret_kept(err: BaseException, caplog: pytest.LogCaptureFixture) -> None:
    """The token is not in the error, its traceback, or the log."""
    assert FAKE_TOKEN not in str(err)
    assert FAKE_TOKEN not in "".join(traceback.format_exception(err))
    assert FAKE_TOKEN not in caplog.text


@pytest.mark.parametrize("case", list(CASES))
async def test_notify_errors(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
    case: str,
) -> None:
    """notify.send_message maps every refusal to a clear error."""
    caplog.set_level(logging.DEBUG)
    mock_kwargs, error_class, message = CASES[case]
    aioclient_mock.post(CHANNEL_URL, **mock_kwargs)

    with pytest.raises(error_class) as exc_info:
        await hass.services.async_call(
            NOTIFY_DOMAIN,
            "send_message",
            {"entity_id": ENTITY_ID, "message": "Hello"},
            blocking=True,
        )

    assert str(exc_info.value) == message
    assert exc_info.value.translation_domain == DOMAIN
    _assert_secret_kept(exc_info.value, caplog)


@pytest.mark.parametrize(
    "case", ["404", "409", "429-retry-after", "client-error-with-url"]
)
async def test_send_errors(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
    case: str,
) -> None:
    """anypush.send maps refusals the same way."""
    caplog.set_level(logging.DEBUG)
    mock_kwargs, error_class, message = CASES[case]
    aioclient_mock.post(CHANNEL_URL, **mock_kwargs)

    with pytest.raises(error_class) as exc_info:
        await hass.services.async_call(
            DOMAIN,
            "send",
            {"entity_id": ENTITY_ID, "message": "Hello", "priority": "high"},
            blocking=True,
        )

    assert str(exc_info.value) == message
    _assert_secret_kept(exc_info.value, caplog)


@pytest.mark.parametrize("case", list(CASES))
async def test_heartbeat_errors(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
    case: str,
) -> None:
    """anypush.heartbeat maps every refusal to a clear error."""
    caplog.set_level(logging.DEBUG)
    mock_kwargs, error_class, message = CASES[case]
    aioclient_mock.post(f"{CHANNEL_URL}/1", **mock_kwargs)

    with pytest.raises(error_class) as exc_info:
        await hass.services.async_call(
            DOMAIN,
            "heartbeat",
            {"config_entry_id": init_integration.entry_id, "status": 1},
            blocking=True,
        )

    assert str(exc_info.value) == message
    _assert_secret_kept(exc_info.value, caplog)
