"""Tests for the Poem.town diagnostics."""

from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.components.diagnostics import get_diagnostics_for_config_entry
from pytest_homeassistant.typing import ClientSessionGenerator

from homeassistant.components.diagnostics import REDACTED
from homeassistant.core import HomeAssistant


async def test_diagnostics_redacts_credentials(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    init_integration: MockConfigEntry,
) -> None:
    """The token and screen ID never end up in a diagnostics download."""
    assert await get_diagnostics_for_config_entry(
        hass, hass_client, init_integration
    ) == {"entry_data": {"token": REDACTED, "screen_id": REDACTED}}
