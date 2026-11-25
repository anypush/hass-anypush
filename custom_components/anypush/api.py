"""HTTP client for one anypush channel.

The channel address is a secret: anyone who has it can push to the owner's
phone. Nothing in this module logs it, puts it in an exception message, or
chains an aiohttp exception (whose text can contain the request URL).
"""

import hashlib
import json
import logging
from typing import Any

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from .const import ADDRESS_RE, CHANNEL_BASE_URL, DOMAIN, TOKEN_RE, USER_AGENT

_LOGGER = logging.getLogger(__name__)

REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=10)
MAX_SERVER_TEXT = 300
REDACTED = "***"


def parse_token(value: str) -> str | None:
    """Return the token from a channel address or a bare token, else None."""
    value = value.strip()
    if TOKEN_RE.fullmatch(value):
        return value
    if match := ADDRESS_RE.fullmatch(value):
        return match["token"]
    return None


def channel_id(token: str) -> str:
    """Return a stable identifier for a channel that does not reveal its token."""
    return hashlib.sha256(token.encode()).hexdigest()


class AnypushChannel:
    """One anypush channel, addressed by its secret token."""

    def __init__(self, session: aiohttp.ClientSession, token: str) -> None:
        """Initialize the channel."""
        self._session = session
        self._token = token
        self._url = CHANNEL_BASE_URL + token
        self.channel_id = channel_id(token)
        # Short, non-secret reference for log lines.
        self._log_ref = self.channel_id[:8]

    async def async_send(
        self,
        message: str,
        *,
        title: str | None = None,
        priority: str | None = None,
        url: str | None = None,
    ) -> None:
        """Send a message to the channel."""
        payload: dict[str, Any] = {"message": message}
        if title:
            payload["title"] = title
        if priority:
            payload["priority"] = priority
        if url:
            payload["url"] = url
        answer = await self._async_post(self._url, payload)
        _LOGGER.debug(
            "anypush channel %s accepted message %s (duplicate: %s)",
            self._log_ref,
            answer.get("id"),
            answer.get("duplicate"),
        )

    async def async_heartbeat(self, status: int) -> None:
        """Report a job's exit status (0 is a silent heartbeat)."""
        await self._async_post(f"{self._url}/{status}", None)
        _LOGGER.debug("anypush channel %s took exit status %s", self._log_ref, status)

    async def _async_post(
        self, url: str, payload: dict[str, Any] | None
    ) -> dict[str, Any]:
        """POST to the channel and map every failure to a clear error."""
        try:
            async with self._session.post(
                url,
                json=payload,
                headers={"User-Agent": USER_AGENT},
                timeout=REQUEST_TIMEOUT,
                allow_redirects=False,
            ) as response:
                status = response.status
                retry_after = response.headers.get("Retry-After", "")
                text = await response.text()
        except TimeoutError:
            # "from None": the chained exception could carry the address.
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="timeout"
            ) from None
        except aiohttp.ClientError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="cannot_connect",
                translation_placeholders={"error": type(err).__name__},
            ) from None

        body = _json_object(text)
        if 200 <= status < 300:
            return body
        _LOGGER.debug("anypush channel %s answered HTTP %s", self._log_ref, status)
        raise self._error(status, body, retry_after.strip())

    def _error(
        self, status: int, body: dict[str, Any], retry_after: str
    ) -> HomeAssistantError:
        """Return the error for a refused request."""
        if status == 404:
            return HomeAssistantError(
                translation_domain=DOMAIN, translation_key="channel_not_found"
            )
        if status == 409:
            return HomeAssistantError(
                translation_domain=DOMAIN, translation_key="checkin_channel"
            )
        if status == 413:
            return ServiceValidationError(
                translation_domain=DOMAIN, translation_key="too_large"
            )
        if status == 422:
            if (reason := self._server_text(body)) is None:
                return ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="invalid_message"
                )
            return ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_message_reason",
                translation_placeholders={"reason": reason},
            )
        if status in (429, 503):
            key = "rate_limited" if status == 429 else "unavailable"
            if retry_after.isdigit():
                return HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key=f"{key}_retry_after",
                    translation_placeholders={"retry_after": retry_after},
                )
            return HomeAssistantError(translation_domain=DOMAIN, translation_key=key)
        return HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="unexpected_status",
            translation_placeholders={"status": str(status)},
        )

    def _server_text(self, body: dict[str, Any]) -> str | None:
        """Return the server's explanation, without the token, kept short."""
        message = body.get("message")
        if not isinstance(message, str) or not message.strip():
            return None
        message = message.replace(self._token, REDACTED).strip()
        if len(message) > MAX_SERVER_TEXT:
            # Home Assistant strips trailing periods from error messages,
            # so the cut is marked with a single ellipsis character.
            message = message[: MAX_SERVER_TEXT - 1] + "…"
        return message


def _json_object(text: str) -> dict[str, Any]:
    """Parse a JSON object answer; anything else is an empty answer."""
    try:
        value = json.loads(text)
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


type AnypushConfigEntry = ConfigEntry[AnypushChannel]
