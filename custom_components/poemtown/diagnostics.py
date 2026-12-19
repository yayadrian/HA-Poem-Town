"""Diagnostics platform for the Poem.town integration."""

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_TOKEN
from homeassistant.core import HomeAssistant

from . import PoemTownConfigEntry
from .const import CONF_SCREEN_ID

TO_REDACT = {CONF_SCREEN_ID, CONF_TOKEN}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: PoemTownConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    return {"entry_data": async_redact_data(entry.data, TO_REDACT)}
