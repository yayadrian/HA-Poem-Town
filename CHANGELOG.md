# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.2.0] - 2026-12-19

### Changed

- **Breaking:** Home Assistant 2026.11.0 or newer is now required. Install the
  integration through the Marketplace, which replaces HACS from that version on.
- Setup no longer asks for a name, in line with Home Assistant guidelines. Rename
  the device in Home Assistant instead. Existing clocks keep their name.
- Errors shown when a note can't be posted are now translatable, and say whether
  the note, the token, a rate limit or the connection is the cause.
- Notes sent to a clock at the same time are posted one by one, in order.
- The icon is now bundled in the `brand` directory, so Home Assistant shows it.
- The manifest lists categories and connectivity, so the integration can be found
  by them in the Marketplace.

### Added

- Downloadable diagnostics, with the token and screen ID removed.
- Documentation on use cases, limitations, troubleshooting and removal.

### Fixed

- A request to Poem.town that timed out was not handled, and caused an
  unexpected error in setup and when sending a note. Requests now time out after
  30 seconds.
- A note that was posted could still be reported as failed if the response could
  not be read.

## [0.1.0] - 2026-06-06

Initial release.

### Added

- Config-flow setup (no YAML), one clock per entry, each as its own device.
- A `notify` entity per configured clock for posting notes (1–140 characters)
  via `notify.send_message`.
- Reconfigure and reauth flows for updating a clock's API token without
  removing and re-adding the integration.
- Credential verification during setup by posting a short confirmation note
  (the Web API has no read endpoint to test against).
- HACS metadata, hassfest/HACS validation workflow, and a Ruff + pytest CI
  workflow.

[Unreleased]: https://github.com/yayadrian/HA-Poem-Town/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/yayadrian/HA-Poem-Town/releases/tag/v0.2.0
[0.1.0]: https://github.com/yayadrian/HA-Poem-Town/releases/tag/v0.1.0
