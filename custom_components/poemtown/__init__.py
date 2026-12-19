"""The Poem.town integration."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_TOKEN, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import PoemTownClient
from .const import CONF_SCREEN_ID

PLATFORMS: list[Platform] = [Platform.NOTIFY]

type PoemTownConfigEntry = ConfigEntry[PoemTownClient]


async def async_setup_entry(hass: HomeAssistant, entry: PoemTownConfigEntry) -> None:
    """Set up Poem.town from a config entry."""
    # The only API endpoint posts a note to the clock, so the credentials can't
    # be checked here without a visible side effect on every restart.
    entry.runtime_data = PoemTownClient(
        session=async_get_clientsession(hass),
        token=entry.data[CONF_TOKEN],
        screen_id=entry.data[CONF_SCREEN_ID],
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)


async def async_unload_entry(hass: HomeAssistant, entry: PoemTownConfigEntry) -> None:
    """Unload a config entry."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)
