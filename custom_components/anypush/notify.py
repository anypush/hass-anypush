"""Notify entity for an anypush channel."""

from homeassistant.components.notify import NotifyEntity, NotifyEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import AnypushConfigEntry
from .const import DOMAIN

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AnypushConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the notify entity of one channel."""
    async_add_entities([AnypushNotifyEntity(entry)])


class AnypushNotifyEntity(NotifyEntity):
    """Sends messages to one anypush channel."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_supported_features = NotifyEntityFeature.TITLE

    def __init__(self, entry: AnypushConfigEntry) -> None:
        """Initialize the entity."""
        self._channel = entry.runtime_data
        self._attr_unique_id = self._channel.channel_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._channel.channel_id)},
            name=entry.title,
            manufacturer="anypush",
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_send_message(self, message: str, title: str | None = None) -> None:
        """Send a message (the notify.send_message action)."""
        await self._channel.async_send(message, title=title)

    async def async_send(
        self,
        message: str,
        title: str | None = None,
        priority: str | None = None,
        url: str | None = None,
    ) -> None:
        """Send a message with priority and tap link (the anypush.send action)."""
        await self._channel.async_send(message, title=title, priority=priority, url=url)
        self._async_record_notification()
