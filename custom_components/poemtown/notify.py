"""Notify platform for the Poem.town integration."""

from typing import override

from homeassistant.components.notify import NotifyEntity
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PoemTownConfigEntry
from .api import (
    PoemTownAuthError,
    PoemTownConnectionError,
    PoemTownError,
    PoemTownRateLimitError,
    PoemTownValidationError,
)
from .const import CONF_SCREEN_ID, DEFAULT_NAME, DOMAIN, MAX_NOTE_LENGTH

# Post notes one at a time so they reach the clock in the order they were sent
PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PoemTownConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the Poem.town notify entity from a config entry."""
    async_add_entities([PoemTownNotifyEntity(entry)])


class PoemTownNotifyEntity(NotifyEntity):
    """Posts notes to a Poem.town clock screen."""

    _attr_has_entity_name = True
    _attr_name = None

    def __init__(self, entry: PoemTownConfigEntry) -> None:
        """Initialise the notify entity."""
        self._entry = entry
        self._client = entry.runtime_data
        screen_id = entry.data[CONF_SCREEN_ID]
        self._attr_unique_id = screen_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, screen_id)},
            # Entries created by version 0.1.0 store a user-supplied name
            name=entry.data.get(CONF_NAME, DEFAULT_NAME),
            manufacturer="Poem.town",
        )

    @override
    async def async_send_message(self, message: str, title: str | None = None) -> None:
        """Post a note to the clock's screen."""
        if not message.strip():
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="note_empty"
            )
        if len(message) > MAX_NOTE_LENGTH:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="note_too_long",
                translation_placeholders={
                    "length": str(len(message)),
                    "max_length": str(MAX_NOTE_LENGTH),
                },
            )
        try:
            await self._client.async_post_note(message)
        except PoemTownAuthError as err:
            self._entry.async_start_reauth(self.hass)
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="invalid_auth"
            ) from err
        except PoemTownRateLimitError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="rate_limited"
            ) from err
        except PoemTownValidationError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="note_rejected"
            ) from err
        except PoemTownConnectionError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="cannot_connect"
            ) from err
        except PoemTownError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="post_failed"
            ) from err
