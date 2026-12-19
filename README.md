**⚠️ Disclaimer: This integration is unofficial and not officially supported or endorsed by Poem.town. Use at your own risk.**

# Poem.town 🪶 — Custom Home Assistant integration

[![Validate](https://github.com/yayadrian/HA-Poem-Town/actions/workflows/validate.yml/badge.svg)](https://github.com/yayadrian/HA-Poem-Town/actions/workflows/validate.yml)
[![Test](https://github.com/yayadrian/HA-Poem-Town/actions/workflows/test.yml/badge.svg)](https://github.com/yayadrian/HA-Poem-Town/actions/workflows/test.yml)

A custom [Home Assistant](https://www.home-assistant.io/) integration for
[Poem.town](https://poem.town) clocks. It lets Home Assistant post notes to a
clock's screen using the [Poem.town Web API](https://poem.town/developer/web-api).
A Poem.town clock tells the time with a new rhyming poem every minute.

> The Web API currently exposes a single capability: **posting a note** to a
> clock. The note appears on the screen the next time the clock checks in.
> There are no read/status endpoints, so this integration provides a
> **notify entity** rather than sensors.

## Supported devices

Any Poem.town clock that you own and that has a Web API token. Each clock is
added separately and becomes its own device.

## Features

- Set up from the Home Assistant user interface, no YAML needed.
- One `notify` entity per clock for posting notes of 1 to 140 characters. Its
  state is the time the last note was sent from Home Assistant.
- Home Assistant asks for a new API token when the current one is rejected, and
  you can also replace the token yourself at any time.

### Use cases

- Show a reminder, such as which bin to put out tonight.
- Greet someone when they arrive home.
- Display a short message written by one of your automations.

## Requirements

- Home Assistant **2026.11.0** or newer.
- A Poem.town clock that you have claimed, with a Web API token for that clock.

<!-- ha-marketplace:exclude-start -->
## Installation

### Marketplace

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=yayadrian&repository=HA-Poem-Town&category=integration)

1. Select the button above. If the Marketplace does not know this repository
   yet, it offers to add it as a custom repository first.
2. Install **Poem.town**.

### Manual

1. Copy `custom_components/poemtown` into your Home Assistant `config/custom_components/` directory.
2. Restart Home Assistant.
<!-- ha-marketplace:exclude-end -->

## Configuration

[![Open your Home Assistant instance and start setting up Poem.town.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=poemtown)

1. Select the button above, or go to **Settings → Devices & services → Add
   integration** and search for **Poem.town**.
2. On poem.town, open the **Dashboard**, choose your clock, and select
   **Settings**. Both values below are on that page.
3. Enter:
   - **API token**: the token of this clock, from the **Web API** section.
     Generate one there if the clock has none. It starts with `poem_`.
   - **Screen ID**: the ID shown after **Screen ID** at the top of the page, for
     example `80AB412341234`. Use the full ID, not the four-character code of
     the clock.

During setup, the integration posts a short confirmation note to the clock to
check these values, because the API has no other way to test them. The same
happens when you replace the token.

The new device is called **Poem.town clock**. If you have more than one clock,
rename the device to tell them apart.

## Usage

Call the `notify.send_message` action targeting the created notify entity:

```yaml
action: notify.send_message
target:
  entity_id: notify.poem_town_clock
data:
  message: "Hello from Home Assistant!"
```

For example, this automation posts a reminder every Tuesday evening:

```yaml
alias: Bin day reminder
triggers:
  - trigger: time
    at: "18:00:00"
    weekday: tue
actions:
  - action: notify.send_message
    target:
      entity_id: notify.poem_town_clock
    data:
      message: "Put the recycling out tonight!"
```

## How data is updated

The integration only sends data; it never polls Poem.town. A note is posted
immediately, and the clock shows it the next time it checks in.

## Known limitations

- Notes are limited to 140 characters. Longer messages raise an error instead
  of being shortened.
- The optional `title` field is ignored. Only `message` is sent.
- The API can't report whether a note was shown or whether the clock is online,
  so the entity never becomes unavailable when there is a problem.

## Troubleshooting

### Home Assistant asks for a new token

Poem.town rejected the token, for example because it was rotated or deleted, or
because you unclaimed the clock. Generate a new token on poem.town and follow
the prompt under **Settings → Devices & services**. To replace the token before
it stops working, open the three-dot menu of the Poem.town entry and select
**Reconfigure**.

### A note does not appear on the clock

If the action succeeded, the note is waiting for the clock's next check-in. If
it failed, the error says why, for example that the note is too long or that
Poem.town could not be reached. For more detail, such as the response to a note
that was rejected, open the three-dot menu on the integration page, select
**Enable debug logging**, send the note again, and select **Show logs**.

### Reporting a problem

Open the three-dot menu of the Poem.town entry, select **Download
diagnostics**, and attach the file to a
[new issue](https://github.com/yayadrian/HA-Poem-Town/issues). The token and the
screen ID are removed from the file.

## Removal

1. Go to **Settings → Devices & services → Poem.town**, open the three-dot menu
   of each entry, and select **Delete**.
2. Remove **Poem.town** in the Marketplace, or delete the
   `config/custom_components/poemtown` directory if you installed it manually.
3. Restart Home Assistant.

You can then delete the API token on poem.town.

<!-- ha-marketplace:exclude-start -->
## API reference

- Base URL: `https://poem.town/api/v1`
- Endpoint: `POST /notes` with `{ "screenId": "...", "body": "..." }`
- Auth: `Authorization: Bearer poem_...`

## Development

Run the linter and tests the same way CI does:

```bash
python3.14 -m venv .venv
.venv/bin/pip install -r requirements_test.txt
.venv/bin/ruff check custom_components tests
.venv/bin/ruff format --check custom_components tests
.venv/bin/mypy
.venv/bin/pytest --cov
```

The integration tracks the Home Assistant
[integration quality scale](https://contributors.home-assistant.io/core/quality-scale/)
in [`quality_scale.yaml`](custom_components/poemtown/quality_scale.yaml).

See [CHANGELOG.md](CHANGELOG.md) for release notes.
<!-- ha-marketplace:exclude-end -->

## Disclaimer

This is an unofficial, community integration and is not affiliated with Poem.town.
