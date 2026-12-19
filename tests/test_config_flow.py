"""Tests for the Poem.town config, reconfigure, and reauth flows."""

from collections.abc import Generator
from http import HTTPStatus
from typing import Any
from unittest.mock import AsyncMock, patch

import aiohttp
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.poemtown.const import CONF_SCREEN_ID, DOMAIN, NOTES_ENDPOINT
from homeassistant.config_entries import SOURCE_USER, ConfigFlowResult
from homeassistant.const import CONF_TOKEN
from homeassistant.core import DOMAIN as HOMEASSISTANT_DOMAIN, HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.translation import async_get_translations

from . import SCREEN_ID, TOKEN

USER_INPUT = {CONF_TOKEN: TOKEN, CONF_SCREEN_ID: SCREEN_ID}
NEW_TOKEN = "poem_newtoken"

FLOW_ERRORS = pytest.mark.parametrize(
    ("response", "error"),
    [
        pytest.param(
            {"status": HTTPStatus.UNAUTHORIZED}, "invalid_auth", id="unauthorized"
        ),
        pytest.param(
            {"status": HTTPStatus.UNPROCESSABLE_ENTITY},
            "invalid_screen_id",
            id="rejected",
        ),
        pytest.param(
            {"status": HTTPStatus.TOO_MANY_REQUESTS},
            "cannot_connect",
            id="rate-limited",
        ),
        pytest.param(
            {"status": HTTPStatus.INTERNAL_SERVER_ERROR},
            "cannot_connect",
            id="server-error",
        ),
        pytest.param(
            {"exc": aiohttp.ClientConnectionError()}, "cannot_connect", id="unreachable"
        ),
        pytest.param({"exc": TimeoutError()}, "cannot_connect", id="timeout"),
        pytest.param({"exc": ValueError()}, "unknown", id="unexpected"),
    ],
)


@pytest.fixture(autouse=True)
def mock_setup_entry() -> Generator[AsyncMock]:
    """Prevent the config entry from being set up."""
    with patch(
        "custom_components.poemtown.async_setup_entry", return_value=None
    ) as mock:
        yield mock


async def _start_user_flow(hass: HomeAssistant) -> ConfigFlowResult:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert not result["errors"]
    return result


async def test_user_flow_success_creates_entry(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_setup_entry: AsyncMock,
) -> None:
    """A successful flow posts a note and creates the entry."""
    aioclient_mock.post(NOTES_ENDPOINT, status=HTTPStatus.CREATED)
    result = await _start_user_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, CONF_SCREEN_ID: f" {SCREEN_ID} "}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == f"Poem.town clock {SCREEN_ID}"
    assert result["data"] == USER_INPUT
    assert result["result"].unique_id == SCREEN_ID
    assert aioclient_mock.call_count == 1
    assert aioclient_mock.mock_calls[0][2]["screenId"] == SCREEN_ID
    assert len(mock_setup_entry.mock_calls) == 1


@FLOW_ERRORS
async def test_user_flow_recovers_from_errors(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
    response: dict[str, Any],
    error: str,
) -> None:
    """Each failure is shown, after which the flow can still be finished."""
    aioclient_mock.post(NOTES_ENDPOINT, **response)
    result = await _start_user_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}
    # Only unexpected errors are logged
    assert ("Unexpected exception" in caplog.text) is (error == "unknown")

    aioclient_mock.clear_requests()
    aioclient_mock.post(NOTES_ENDPOINT, status=HTTPStatus.CREATED)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_user_flow_recovers_from_empty_screen_id(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A blank screen ID is rejected before any network call."""
    result = await _start_user_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, CONF_SCREEN_ID: "  "}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_SCREEN_ID: "invalid_screen_id"}
    assert aioclient_mock.call_count == 0

    aioclient_mock.post(NOTES_ENDPOINT, status=HTTPStatus.CREATED)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_user_flow_duplicate_aborts(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Adding a configured clock aborts without posting a note to it."""
    mock_config_entry.add_to_hass(hass)

    result = await _start_user_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert aioclient_mock.call_count == 0


async def test_flow_texts_exist(hass: HomeAssistant) -> None:
    """Every step, field, error and abort reason of the flows has a text."""
    keys = {
        "abort.already_configured",
        *(
            f"error.{error}"
            for error in (
                "cannot_connect",
                "invalid_auth",
                "invalid_screen_id",
                "unknown",
            )
        ),
    }
    for step, fields in {
        "user": (CONF_TOKEN, CONF_SCREEN_ID),
        "reauth_confirm": (CONF_TOKEN,),
        "reconfigure": (CONF_TOKEN,),
    }.items():
        keys |= {f"step.{step}.title", f"step.{step}.description"}
        for field in fields:
            keys |= {
                f"step.{step}.data.{field}",
                f"step.{step}.data_description.{field}",
            }

    translations = await async_get_translations(hass, "en", "config", [DOMAIN])
    assert set(translations) == {f"component.{DOMAIN}.config.{key}" for key in keys}


TOKEN_FLOWS = pytest.mark.parametrize(
    ("start_flow", "step_id", "reason"),
    [
        pytest.param(
            "start_reauth_flow", "reauth_confirm", "reauth_successful", id="reauth"
        ),
        pytest.param(
            "start_reconfigure_flow",
            "reconfigure",
            "reconfigure_successful",
            id="reconfigure",
        ),
    ],
)


@TOKEN_FLOWS
async def test_token_flow_updates_token(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    start_flow: str,
    step_id: str,
    reason: str,
) -> None:
    """Reauth and reconfigure verify and store the new token."""
    mock_config_entry.add_to_hass(hass)
    aioclient_mock.post(NOTES_ENDPOINT, status=HTTPStatus.CREATED)

    result = await getattr(mock_config_entry, start_flow)(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == step_id

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_TOKEN: NEW_TOKEN}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == reason
    # The text for these reasons is provided by Home Assistant itself
    assert result["translation_domain"] == HOMEASSISTANT_DOMAIN
    assert mock_config_entry.data == {**USER_INPUT, CONF_TOKEN: NEW_TOKEN}
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1
    _, _, data, headers = aioclient_mock.mock_calls[0]
    assert data["screenId"] == SCREEN_ID
    assert headers["Authorization"] == f"Bearer {NEW_TOKEN}"


@TOKEN_FLOWS
@FLOW_ERRORS
async def test_token_flow_recovers_from_errors(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    mock_config_entry: MockConfigEntry,
    start_flow: str,
    step_id: str,
    reason: str,
    response: dict[str, Any],
    error: str,
) -> None:
    """A failure keeps the old token and the form open until it succeeds."""
    mock_config_entry.add_to_hass(hass)
    aioclient_mock.post(NOTES_ENDPOINT, **response)

    result = await getattr(mock_config_entry, start_flow)(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_TOKEN: NEW_TOKEN}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == step_id
    assert result["errors"] == {"base": error}
    assert mock_config_entry.data[CONF_TOKEN] == TOKEN

    aioclient_mock.clear_requests()
    aioclient_mock.post(NOTES_ENDPOINT, status=HTTPStatus.CREATED)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_TOKEN: NEW_TOKEN}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == reason
    assert mock_config_entry.data[CONF_TOKEN] == NEW_TOKEN
