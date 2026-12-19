"""Tests for the Poem.town API client."""

import asyncio
from http import HTTPStatus
import traceback
from unittest.mock import patch

import aiohttp
from aiohttp import web
from multidict import CIMultiDict, CIMultiDictProxy
import pytest
from pytest_aiohttp import AiohttpServer
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker
from yarl import URL

from custom_components.poemtown.api import (
    PoemTownAuthError,
    PoemTownClient,
    PoemTownConnectionError,
    PoemTownError,
    PoemTownRateLimitError,
    PoemTownValidationError,
)
from custom_components.poemtown.const import MAX_NOTE_LENGTH, NOTES_ENDPOINT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import SCREEN_ID, TOKEN


@pytest.fixture
def client(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> PoemTownClient:
    """Return a client that uses the mocked session."""
    return PoemTownClient(async_get_clientsession(hass), TOKEN, SCREEN_ID)


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(
            '{"success": true, "note": {"id": "1", "postedAt": "2026-01-01"}}',
            id="documented-body",
        ),
        pytest.param("not json", id="unreadable-body"),
    ],
)
async def test_post_note_success_sends_expected_request(
    client: PoemTownClient, aioclient_mock: AiohttpClientMocker, body: str
) -> None:
    """A note is POSTed as documented, and a 201 is enough to succeed."""
    aioclient_mock.post(NOTES_ENDPOINT, status=HTTPStatus.CREATED, text=body)

    await client.async_post_note("hello clock")

    assert aioclient_mock.call_count == 1
    _, url, data, headers = aioclient_mock.mock_calls[0]
    assert str(url) == "https://poem.town/api/v1/notes"
    assert data == {"screenId": SCREEN_ID, "body": "hello clock"}
    assert headers == {"Authorization": f"Bearer {TOKEN}"}


async def test_post_note_accepts_maximum_length(
    client: PoemTownClient, aioclient_mock: AiohttpClientMocker
) -> None:
    """A note of exactly the maximum length is posted."""
    aioclient_mock.post(NOTES_ENDPOINT, status=HTTPStatus.CREATED)
    await client.async_post_note("x" * MAX_NOTE_LENGTH)
    assert aioclient_mock.call_count == 1


@pytest.mark.parametrize(
    "body",
    [
        pytest.param("", id="empty"),
        pytest.param("\n\t ", id="blank"),
        pytest.param("x" * (MAX_NOTE_LENGTH + 1), id="too-long"),
    ],
)
async def test_post_note_invalid_raises_without_calling_api(
    client: PoemTownClient, aioclient_mock: AiohttpClientMocker, body: str
) -> None:
    """Blank and overlong notes are rejected locally with no request."""
    with pytest.raises(PoemTownValidationError):
        await client.async_post_note(body)
    assert aioclient_mock.call_count == 0


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        pytest.param(
            {"status": HTTPStatus.UNAUTHORIZED}, PoemTownAuthError, id="unauthorized"
        ),
        pytest.param(
            {"status": HTTPStatus.UNPROCESSABLE_ENTITY},
            PoemTownValidationError,
            id="rejected",
        ),
        pytest.param(
            {"status": HTTPStatus.TOO_MANY_REQUESTS},
            PoemTownRateLimitError,
            id="rate-limited",
        ),
        pytest.param(
            {"status": HTTPStatus.INTERNAL_SERVER_ERROR},
            PoemTownError,
            id="server-error",
        ),
        pytest.param(
            {"exc": aiohttp.ClientConnectionError()},
            PoemTownConnectionError,
            id="unreachable",
        ),
        pytest.param({"exc": TimeoutError()}, PoemTownConnectionError, id="timeout"),
    ],
)
async def test_post_note_maps_failures(
    client: PoemTownClient,
    aioclient_mock: AiohttpClientMocker,
    response: dict,
    expected: type[PoemTownError],
) -> None:
    """Each failure maps to exactly the matching typed exception."""
    aioclient_mock.post(NOTES_ENDPOINT, **response)
    with pytest.raises(PoemTownError) as err:
        await client.async_post_note("hello")
    assert type(err.value) is expected


async def test_error_response_is_logged_even_if_undecodable(
    client: PoemTownClient,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Debug logging shows what Poem.town answered, but never the token."""
    aioclient_mock.post(
        NOTES_ENDPOINT, status=HTTPStatus.SERVICE_UNAVAILABLE, content=b"down \xff"
    )
    with pytest.raises(PoemTownError):
        await client.async_post_note("hello")
    assert "Poem.town returned HTTP 503: down \ufffd" in caplog.text
    assert TOKEN not in caplog.text


@pytest.mark.parametrize(
    "status", [HTTPStatus.UNPROCESSABLE_ENTITY, HTTPStatus.INTERNAL_SERVER_ERROR]
)
async def test_response_that_repeats_the_request_is_redacted(
    client: PoemTownClient,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
    status: HTTPStatus,
) -> None:
    """Credentials repeated in a response are not logged or raised."""
    aioclient_mock.post(
        NOTES_ENDPOINT,
        status=status,
        text=f"Bad request: {SCREEN_ID} with Bearer {TOKEN}, {TOKEN}",
    )
    with pytest.raises(PoemTownError) as err:
        await client.async_post_note("hello")

    for text in (caplog.text, str(err.value)):
        assert (
            "Bad request: **REDACTED** with Bearer **REDACTED**, **REDACTED**" in text
        )
        assert SCREEN_ID not in text
        assert TOKEN not in text


async def test_token_is_stripped(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A token pasted with spaces around it is sent and redacted without them."""
    aioclient_mock.post(
        NOTES_ENDPOINT, status=HTTPStatus.UNPROCESSABLE_ENTITY, text=f"Bearer {TOKEN}"
    )
    client = PoemTownClient(async_get_clientsession(hass), f" {TOKEN} ", SCREEN_ID)
    with pytest.raises(PoemTownValidationError):
        await client.async_post_note("hello")

    assert aioclient_mock.mock_calls[0][3] == {"Authorization": f"Bearer {TOKEN}"}
    assert "Bearer **REDACTED**" in caplog.text
    assert TOKEN not in caplog.text


async def test_connection_error_does_not_reveal_token(
    client: PoemTownClient,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The request headers that aiohttp adds to its errors are left out."""
    url = URL(NOTES_ENDPOINT)
    headers = CIMultiDictProxy(CIMultiDict({"Authorization": f"Bearer {TOKEN}"}))
    error = aiohttp.ClientResponseError(
        aiohttp.RequestInfo(url, "POST", headers, url),
        (),
        message=f"Bad response {TOKEN}",
    )
    assert TOKEN in repr(error)
    aioclient_mock.post(NOTES_ENDPOINT, exc=error)

    with pytest.raises(PoemTownConnectionError) as err:
        await client.async_post_note("hello")

    logged = caplog.text + "".join(traceback.format_exception(err.value))
    assert "ClientResponseError" in logged
    assert "Bad response **REDACTED**" in logged
    assert TOKEN not in logged


@pytest.mark.usefixtures("socket_enabled")
async def test_post_note_times_out(aiohttp_server: AiohttpServer) -> None:
    """A server that never answers raises an error instead of hanging."""
    release = asyncio.Event()

    async def never_answer(request: web.Request) -> web.Response:
        await release.wait()
        return web.Response(status=HTTPStatus.CREATED)

    app = web.Application()
    app.router.add_post("/notes", never_answer)
    server = await aiohttp_server(app)

    async with aiohttp.ClientSession() as session:
        client = PoemTownClient(session, TOKEN, SCREEN_ID)
        with (
            patch(
                "custom_components.poemtown.api.NOTES_ENDPOINT",
                server.make_url("/notes"),
            ),
            patch(
                "custom_components.poemtown.api.REQUEST_TIMEOUT",
                aiohttp.ClientTimeout(total=0.05),
            ),
            pytest.raises(PoemTownConnectionError, match="TimeoutError"),
        ):
            async with asyncio.timeout(5):
                await client.async_post_note("hello")
    release.set()
