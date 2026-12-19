"""Fixtures for Poem.town tests."""

import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.poemtown.const import CONF_SCREEN_ID, DOMAIN
from homeassistant.const import CONF_TOKEN
from homeassistant.core import HomeAssistant

from . import SCREEN_ID, TOKEN


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """Return a config entry for one clock."""
    return MockConfigEntry(
        domain=DOMAIN,
        unique_id=SCREEN_ID,
        title=f"Poem.town clock {SCREEN_ID}",
        data={CONF_TOKEN: TOKEN, CONF_SCREEN_ID: SCREEN_ID},
    )


@pytest.fixture
async def init_integration(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> MockConfigEntry:
    """Set up the integration with one configured clock.

    The client keeps the session it is created with, so the HTTP mock has to be
    in place before the entry is set up.
    """
    mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    return mock_config_entry
