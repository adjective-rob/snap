# Changelog

Notable changes to Snap. Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [0.2.0-rc.2] - 2026-11-29

### Security

- `setup-mcp.sh` no longer pastes client configs into Python source, where a crafted value could run as code. Invalid configs are reported and left unchanged, and files are replaced atomically.
- Updated Tauri to 2.11.1, fixing an IPC origin confusion advisory, and `time`, `serde_with`, `rand` 0.8 and other crates with published advisories.
- The MCP server requires fastmcp 4.1.2 or newer. The installers and `make build` rebuild its Python environment on every run, so re-running them picks up security fixes and removes packages that are no longer needed. Upgrading in place had left `authlib` 1.8.0, which FastMCP no longer uses, installed with known advisories. A failed rebuild restores the previous environment. On Windows, close the AI tools using Snap before updating.
- The overlay has a Content Security Policy and only the Tauri permissions it uses. Removed the unused shell plugin.
- `~/.snap` and `snap.log` are owner-only from the first run. Nothing is logged to a shared temp directory when there is no home directory.
- Release builds run with a read-only token; GitHub Actions are pinned to commits.
- The MCP server no longer contacts PyPI. FastMCP, the library it runs on, checked pypi.org for a newer FastMCP when the server started (at most once every 12 hours) and cached the answer in its own data folder, outside `~/.snap`. The request carried no annotation data. The check and the startup banner are now off, and tests trace a server session for network use.
- macOS: application names are quoted before being used in AppleScript. Found in code review; not known to be exploitable.

### Fixed

- Text labels: clicking to place a label took keyboard focus away from it, so typing, Enter and Esc did nothing until the field was clicked again.
- `setup-mcp.sh` failed on configs with escaped characters and on install paths containing a quote.
- Debug builds (`make dev`, `cargo test`) did not compile on macOS.

### Added

- End-to-end tests that drive the real app on X11 and Wayland, and CI for every pull request.
- Contributing guide, changelog and pull request template.

### Changed

- Building from source needs Rust 1.88 or newer.
- Source builds use `npm ci`, so they get exactly the locked packages.

## [0.2.0-rc.1] - 2026-11-11

Prerelease. See the [release notes](https://github.com/adjective-rob/snap/releases/tag/v0.2.0-rc.1).

## [0.1.0] - 2026-10-18

First release. See the [release notes](https://github.com/adjective-rob/snap/releases/tag/v0.1.0).

[Unreleased]: https://github.com/adjective-rob/snap/compare/v0.2.0-rc.2...main
[0.2.0-rc.2]: https://github.com/adjective-rob/snap/compare/v0.2.0-rc.1...v0.2.0-rc.2
[0.2.0-rc.1]: https://github.com/adjective-rob/snap/compare/v0.1.0...v0.2.0-rc.1
[0.1.0]: https://github.com/adjective-rob/snap/releases/tag/v0.1.0
