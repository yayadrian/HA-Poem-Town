"""Constants for the Poem.town integration."""

from typing import Final

DOMAIN: Final = "poemtown"

# Config entry keys
CONF_SCREEN_ID: Final = "screen_id"

# Poem.town Web API
API_BASE_URL: Final = "https://poem.town/api/v1"
NOTES_ENDPOINT: Final = f"{API_BASE_URL}/notes"

# API constraints
MAX_NOTE_LENGTH: Final = 140

DEFAULT_NAME: Final = "Poem.town clock"
