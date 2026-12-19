"""Tests for the Poem.town notify entity (behavior via the notify action)."""

import asyncio
from http import HTTPStatus
from typing import Any

import aiohttp
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)
from yarl import URL

from custom_components.poemtown.const import DOMAIN, MAX_NOTE_LENGTH, NOTES_ENDPOINT
from homeassistant.components.notify import (
    ATTR_MESSAGE,
    DOMAIN as NOTIFY_DOMAIN,
    SERVICE_SEND_MESSAGE,
)
from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.const import ATTR_ENTITY_ID, CONF_NAME, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er

from . import SCREEN_ID

ENTITY_ID = "notify.poem_town_clock"


async def _send(hass: HomeAssistant, message: str) -> None:
    await hass.services.async_call(
        NOTIFY_DOMAIN,
        SERVICE_SEND_MESSAGE,
        {ATTR_ENTITY_ID: ENTITY_ID, ATTR_MESSAGE: message},
        blocking=True,
    )


@pytest.mark.parametrize(
    "message",
    [
        pytest.param("hello clock", id="short"),
        pytest.param("x" * MAX_NOTE_LENGTH, id="maximum-length"),
    ],
)
@pytest.mark.usefixtures("init_integration")
async def test_send_message_posts_note(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, message: str
) -> None:
    """Sending a message posts the note and records when it was sent."""
    aioclient_mock.post(NOTES_ENDPOINT, status=HTTPStatus.CREATED)
    assert hass.states.get(ENTITY_ID).state == STATE_UNKNOWN

    await _send(hass, message)

    assert aioclient_mock.call_count == 1
    assert aioclient_mock.mock_calls[0][2] == {"screenId": SCREEN_ID, "body": message}
    assert hass.states.get(ENTITY_ID).state != STATE_UNKNOWN


@pytest.mark.usefixtures("init_integration")
async def test_simultaneous_messages_are_posted_in_order(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A note is only posted once the note before it has been accepted."""
    events: list[str] = []

    async def slow_post(
        method: str, url: URL, data: dict[str, str]
    ) -> AiohttpClientMockResponse:
        events.append(f"start {data['body']}")
        for _ in range(10):
            await asyncio.sleep(0)
        events.append(f"end {data['body']}")
        return AiohttpClientMockResponse(method, url, status=HTTPStatus.CREATED)

    aioclient_mock.post(NOTES_ENDPOINT, side_effect=slow_post)
    await asyncio.gather(_send(hass, "one"), _send(hass, "two"))

    assert events == ["start one", "end one", "start two", "end two"]


@pytest.mark.parametrize(
    ("message", "error"),
    [
        pytest.param("", "The note must not be empty", id="empty"),
        pytest.param("   ", "The note must not be empty", id="blank"),
        pytest.param(
            "x" * (MAX_NOTE_LENGTH + 1),
            "The note is 141 characters long, but the maximum is 140",
            id="too-long",
        ),
    ],
)
@pytest.mark.usefixtures("init_integration")
async def test_send_invalid_message_raises(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    message: str,
    error: str,
) -> None:
    """Blank and overlong messages are a user error; nothing is posted."""
    with pytest.raises(ServiceValidationError) as err:
        await _send(hass, message)
    assert str(err.value) == error
    assert aioclient_mock.call_count == 0


@pytest.mark.parametrize(
    ("response", "error", "reauth_flows"),
    [
        pytest.param(
            {"status": HTTPStatus.UNAUTHORIZED},
            (
                "Poem.town rejected the API token for this clock. "
                "Enter a new token on the Poem.town integration page"
            ),
            1,
            id="unauthorized",
        ),
        pytest.param(
            {"status": HTTPStatus.UNPROCESSABLE_ENTITY},
            (
                "Poem.town did not accept the content of the note. "
                "Enable debug logging to see the reason"
            ),
            0,
            id="rejected",
        ),
        pytest.param(
            {"status": HTTPStatus.TOO_MANY_REQUESTS},
            "Poem.town is receiving too many requests. Try again later",
            0,
            id="rate-limited",
        ),
        pytest.param(
            {"status": HTTPStatus.INTERNAL_SERVER_ERROR},
            (
                "Poem.town returned an unexpected response and did not post the note. "
                "Try again later, or enable debug logging to see the response"
            ),
            0,
            id="server-error",
        ),
        pytest.param(
            {"exc": aiohttp.ClientConnectionError()},
            (
                "Could not get a valid response from Poem.town. Check your network, "
                "and whether the note was posted before you try again. "
                "Enable debug logging to see the reason"
            ),
            0,
            id="unreachable",
        ),
    ],
)
async def test_send_message_failure_raises(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    init_integration: MockConfigEntry,
    response: dict[str, Any],
    error: str,
    reauth_flows: int,
) -> None:
    """Failures raise a translated error; only a 401 starts a reauth flow."""
    aioclient_mock.post(NOTES_ENDPOINT, **response)
    with pytest.raises(HomeAssistantError) as err:
        await _send(hass, "hello clock")
    await hass.async_block_till_done()

    assert str(err.value) == error
    assert hass.states.get(ENTITY_ID).state == STATE_UNKNOWN
    flows = list(init_integration.async_get_active_flows(hass, {SOURCE_REAUTH}))
    assert len(flows) == reauth_flows


async def test_notify_entity_linked_to_clock_device(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    init_integration: MockConfigEntry,
) -> None:
    """The notify entity is attached to a Poem.town device for the clock."""
    entity = entity_registry.async_get(ENTITY_ID)
    assert entity.unique_id == SCREEN_ID

    device = device_registry.async_get(entity.device_id)
    assert device.identifiers == {(DOMAIN, SCREEN_ID)}
    assert device.manufacturer == "Poem.town"
    assert device.name == "Poem.town clock"


async def test_entry_from_0_1_0_keeps_its_name(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    mock_config_entry: MockConfigEntry,
) -> None:
    """The name that version 0.1.0 asked for is still used for the device."""
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        mock_config_entry,
        data={**mock_config_entry.data, CONF_NAME: "Living room clock"},
    )
    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)

    devices = dr.async_entries_for_config_entry(
        device_registry, mock_config_entry.entry_id
    )
    assert [device.name for device in devices] == ["Living room clock"]
    assert hass.states.get("notify.living_room_clock") is not None
