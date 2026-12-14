"""Actions of the anypush integration."""

import probatio

from homeassistant.components.notify import (
    ATTR_MESSAGE,
    ATTR_TITLE,
    DOMAIN as NOTIFY_DOMAIN,
)
from homeassistant.const import ATTR_CONFIG_ENTRY_ID
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.helpers import config_validation as cv, service

from .api import AnypushConfigEntry
from .const import (
    DOMAIN,
    MAX_CHOICE_LENGTH,
    MAX_CHOICES,
    MAX_MESSAGE_LENGTH,
    MAX_STATUS,
    MAX_TITLE_LENGTH,
    MAX_WAIT,
    MIN_CHOICES,
    MIN_STATUS,
    PRIORITIES,
)

SERVICE_SEND = "send"
SERVICE_ASK = "ask"
SERVICE_HEARTBEAT = "heartbeat"

ATTR_PRIORITY = "priority"
ATTR_URL = "url"
ATTR_STATUS = "status"
ATTR_RING = "ring"
ATTR_IMAGE = "image"
ATTR_CHOICES = "choices"
ATTR_REPLY = "reply"
ATTR_DEFAULT = "default"
ATTR_EXPIRES = "expires"
ATTR_WAIT = "wait"

SEND_SCHEMA = cv.make_entity_service_schema(
    {
        probatio.Required(ATTR_MESSAGE): probatio.All(
            cv.string, probatio.Length(min=1, max=MAX_MESSAGE_LENGTH)
        ),
        probatio.Optional(ATTR_TITLE): probatio.All(
            cv.string, probatio.Length(max=MAX_TITLE_LENGTH)
        ),
        probatio.Optional(ATTR_PRIORITY): probatio.In(PRIORITIES),
        probatio.Optional(ATTR_URL): cv.url,
        probatio.Optional(ATTR_RING): cv.boolean,
        probatio.Optional(ATTR_IMAGE): cv.url,
    }
)

ASK_SCHEMA = cv.make_entity_service_schema(
    {
        probatio.Required(ATTR_MESSAGE): probatio.All(
            cv.string, probatio.Length(min=1, max=MAX_MESSAGE_LENGTH)
        ),
        probatio.Optional(ATTR_TITLE): probatio.All(
            cv.string, probatio.Length(max=MAX_TITLE_LENGTH)
        ),
        probatio.Optional(ATTR_CHOICES): probatio.All(
            cv.ensure_list,
            [probatio.All(cv.string, probatio.Length(min=1, max=MAX_CHOICE_LENGTH))],
            probatio.Length(min=MIN_CHOICES, max=MAX_CHOICES),
        ),
        probatio.Optional(ATTR_REPLY, default=False): cv.boolean,
        probatio.Optional(ATTR_DEFAULT): cv.string,
        probatio.Optional(ATTR_EXPIRES): cv.string,
        probatio.Optional(ATTR_WAIT, default=0): probatio.All(
            probatio.Coerce(int), probatio.Range(min=0, max=MAX_WAIT)
        ),
        probatio.Optional(ATTR_RING): cv.boolean,
        probatio.Optional(ATTR_IMAGE): cv.url,
    }
)

HEARTBEAT_SCHEMA = probatio.Schema(
    {
        probatio.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
        probatio.Optional(ATTR_STATUS, default=MIN_STATUS): probatio.All(
            probatio.Coerce(int), probatio.Range(min=MIN_STATUS, max=MAX_STATUS)
        ),
    }
)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the anypush actions."""

    # anypush.send targets the notify entity of a channel.
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_SEND,
        entity_domain=NOTIFY_DOMAIN,
        schema=SEND_SCHEMA,
        func="async_send",
    )

    # anypush.ask sends a question; with a wait it returns the answer.
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_ASK,
        entity_domain=NOTIFY_DOMAIN,
        schema=ASK_SCHEMA,
        func="async_ask",
        supports_response=SupportsResponse.OPTIONAL,
    )

    async def async_heartbeat(call: ServiceCall) -> None:
        """Report a job's exit status to a channel."""
        entry: AnypushConfigEntry = service.async_get_config_entry(
            hass, DOMAIN, call.data[ATTR_CONFIG_ENTRY_ID]
        )
        await entry.runtime_data.async_heartbeat(call.data[ATTR_STATUS])

    # anypush.heartbeat targets the channel (config entry): it is not a
    # notification sent by Home Assistant, so the entity state stays as is.
    hass.services.async_register(
        DOMAIN,
        SERVICE_HEARTBEAT,
        async_heartbeat,
        schema=HEARTBEAT_SCHEMA,
    )
