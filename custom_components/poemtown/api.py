"""Lightweight async client for the Poem.town Web API."""

from http import HTTPStatus
import logging

import aiohttp

from .const import MAX_NOTE_LENGTH, NOTES_ENDPOINT

_LOGGER = logging.getLogger(__name__)

REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)


class PoemTownError(Exception):
    """Base error for the Poem.town API."""


class PoemTownConnectionError(PoemTownError):
    """Raised when Poem.town can't be reached or does not answer in time."""


class PoemTownAuthError(PoemTownError):
    """Raised when the API token is missing, malformed, or mismatched (401)."""


class PoemTownValidationError(PoemTownError):
    """Raised when the request fails validation (422)."""


class PoemTownRateLimitError(PoemTownError):
    """Raised when the API rate limit is hit (429)."""


class PoemTownClient:
    """Minimal client for the Poem.town Web API.

    The Web API currently exposes a single endpoint: posting a note to a
    clock's screen. See https://poem.town/developer/web-api.
    """

    def __init__(
        self,
        session: aiohttp.ClientSession,
        token: str,
        screen_id: str,
    ) -> None:
        """Initialise the client with a session and per-clock credentials."""
        self._session = session
        # A pasted token can end in a space, which servers ignore in a header.
        self._token = token.strip()
        self._screen_id = screen_id

    def _redact(self, text: str) -> str:
        """Remove the credentials from text that can repeat the request."""
        for secret in filter(None, (self._token, self._screen_id)):
            text = text.replace(secret, "**REDACTED**")
        return text

    async def async_post_note(self, body: str) -> None:
        """Post a note to the clock's screen.

        Raises a :class:`PoemTownError` subclass on failure. The response body
        of a successful post is deliberately not read: the note is already
        queued, so a malformed body must not be reported as a failure.
        """
        if not body.strip():
            raise PoemTownValidationError("Note body must not be empty")
        if len(body) > MAX_NOTE_LENGTH:
            raise PoemTownValidationError(
                f"Note body exceeds {MAX_NOTE_LENGTH} characters"
            )

        try:
            async with self._session.post(
                NOTES_ENDPOINT,
                headers={"Authorization": f"Bearer {self._token}"},
                json={"screenId": self._screen_id, "body": body},
                timeout=REQUEST_TIMEOUT,
            ) as resp:
                if resp.status == HTTPStatus.CREATED:
                    return
                if resp.status == HTTPStatus.UNAUTHORIZED:
                    raise PoemTownAuthError("Invalid or mismatched API token")
                if resp.status == HTTPStatus.TOO_MANY_REQUESTS:
                    raise PoemTownRateLimitError("Rate limited by Poem.town")
                text = self._redact(await resp.text(errors="replace"))
                _LOGGER.debug("Poem.town returned HTTP %s: %s", resp.status, text)
                if resp.status == HTTPStatus.UNPROCESSABLE_ENTITY:
                    raise PoemTownValidationError(f"Validation failed: {text}")
                raise PoemTownError(f"Unexpected response {resp.status}: {text}")
        except (aiohttp.ClientError, TimeoutError) as err:
            # The repr of some aiohttp errors contains the request headers, and
            # with them the API token. Only use the type and the redacted message,
            # and leave the original error out of tracebacks.
            reason = self._redact(f"{type(err).__name__}: {err}")
            _LOGGER.debug("Could not connect to Poem.town: %s", reason)
            raise PoemTownConnectionError(f"Connection error: {reason}") from None
