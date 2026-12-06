# Changelog

Notable changes to Snap. Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [0.2.1] - 2026-12-06

A fix for the Linux crash on closing the overlay, and dependency updates that clear the open security advisories. macOS and Windows are still best effort: this release has not been opened on either, and it moves Tauri two minor versions.

### Fixed

- Linux (X11): Snap occasionally crashed while the overlay was closing, after the annotation had been saved. Snap now ends the process as soon as its event loop finishes, without running exit handlers. In the test container the crash went from 5 in 800 quits to 0 in 1,600. ([#27](https://github.com/adjective-rob/snap/issues/27))

### Changed

- Tauri 2.13 (from 2.11), with its newer GTK bindings; `gio` and `glib` move to 0.22 to match. This removes the `glib` and `rand` versions that had security advisories.
- `png` 0.18, `dirs` 7, `windows` 0.62 and `base64` 0.23.
- End-to-end tests: `--repeat N` to measure a failure that only happens sometimes, a check that the webview's helper processes exit with the app, and no test ignores a crash.

## [0.2.0] - 2026-11-29

The code is the same as 0.2.0-rc.2. Upgrading from 0.1.0 brings everything under 0.2.0-rc.2 and 0.2.0-rc.1 below, including their security fixes.

macOS and Windows are best effort in this release: CI builds and unit-tests them but never opens the app. See [Platform Status](README.md#platform-status).

### Known issues

- Linux (X11): Snap occasionally crashes while the overlay is closing. In the one CI failure, the annotation had already been saved. Not known to be new in this release. ([#27](https://github.com/adjective-rob/snap/issues/27))

### Changed

- The README says which platforms are supported and which are best effort.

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

### Security

- The MCP server reads only regular files directly inside `~/.snap/inbox`. Before, `get_annotation` accepted names that led outside it, and a symlink in the inbox could point an agent at another file.
- Raw screen captures go to fresh, hard-to-guess names in the owner-only `~/.snap/captures` instead of one fixed name in the system temp directory, and are deleted when the overlay closes. Saved annotations never overwrite an existing file or write through a link.
- Added a security policy with private reporting.

### Added

- One-command installer for Windows (`install.ps1`).

## [0.1.0] - 2026-10-18

First release. See the [release notes](https://github.com/adjective-rob/snap/releases/tag/v0.1.0).

[Unreleased]: https://github.com/adjective-rob/snap/compare/v0.2.1...main
[0.2.1]: https://github.com/adjective-rob/snap/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/adjective-rob/snap/compare/v0.2.0-rc.2...v0.2.0
[0.2.0-rc.2]: https://github.com/adjective-rob/snap/compare/v0.2.0-rc.1...v0.2.0-rc.2
[0.2.0-rc.1]: https://github.com/adjective-rob/snap/compare/v0.1.0...v0.2.0-rc.1
[0.1.0]: https://github.com/adjective-rob/snap/releases/tag/v0.1.0
