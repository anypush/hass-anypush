"""The anypush integration: Home Assistant notifications on your Android phone."""

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import AnypushChannel, AnypushConfigEntry
from .const import CONF_TOKEN, DOMAIN
from .services import async_setup_services

PLATFORMS: list[Platform] = [Platform.NOTIFY]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the anypush actions."""
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: AnypushConfigEntry) -> bool:
    """Set up one anypush channel."""
    entry.runtime_data = AnypushChannel(
        async_get_clientsession(hass), entry.data[CONF_TOKEN]
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: AnypushConfigEntry) -> bool:
    """Unload one anypush channel."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
