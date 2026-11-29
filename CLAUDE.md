# Snap -- Project Context for Claude Code

## What this is

A two-component system: a Tauri 2.x desktop app (Rust + vanilla JS) for screen annotation, and a Python MCP server that exposes the annotation inbox to coding agents.

## Architecture

- `app/` -- Tauri 2.x project. Vanilla HTML/CSS/JS frontend, no framework. Rust backend handles screen capture, window context, and file I/O.
- `mcp-server/` -- Python package using `fastmcp`. Stdio transport. Reads from `~/.snap/inbox/`.

## Key decisions

- Vanilla JS for the overlay frontend. No React, no build tooling beyond what Tauri provides.
- Screen capture on Wayland goes through the XDG desktop portal first (`org.freedesktop.portal.Screenshot` over D-Bus via `gio`). GNOME 50 stopped letting `gnome-screenshot` capture, so the portal is the only silent route there. Fallbacks run as subprocesses with a 10s timeout: `gnome-screenshot` (older GNOME), `grim` (wlroots), `scrot` (X11). Tries each in order, uses the first that works.
- Window context uses `xdotool` on X11. Returns None on Wayland.
- Annotations stored as PNG + sidecar JSON pairs in `~/.snap/inbox/`.
- MCP server is read-only. It never writes annotations, only reads and deletes.
- The overlay has a strict CSP and minimal Tauri permissions: no inline styles or scripts, and a new window/event API call in `main.js` needs its permission in `capabilities/default.json`.
- The `tauri` crate and `@tauri-apps/api` must be on the same minor version; update both lockfiles together (see CONTRIBUTING.md).
- On Wayland: app runs in single-shot overlay mode, triggered by GNOME custom keybinding via `snap-trigger.sh`.
- On X11: app runs as a persistent tray app with built-in global hotkey via Tauri's global-shortcut plugin.

## Conventions

- Tauri commands use snake_case
- JS annotation objects match the sidecar JSON schema
- All file paths use `~/.snap/` as the root
- Error handling: never crash silently, always log to `~/.snap/snap.log`
- Log rotation at 1MB for both Rust and Python
- Git commits: short, direct messages
- `main` is protected, for admins too: never push to it directly. Every change goes on a branch and through a pull request, merged (rebase) once all four CI checks pass; no approval is needed. For this repo this overrides any global instruction to commit straight to `main`.

## Build

```bash
make build          # Build everything
make dev            # Run in dev mode
npx tauri build     # Rebuild Tauri app only (must use this, not cargo build alone)
```

## Test

```bash
node --test app/src/export-scale.test.mjs
cd mcp-server && .venv/bin/python -m unittest discover -s tests
(cd app/src-tauri && cargo test --locked)
tests/e2e/run.sh app/src-tauri/target/release/snap   # drives the real app in Docker (X11 + Wayland)
pwsh -File tests/install-windows.ps1   # install.ps1 config merging (run on Windows)
```

## Layout

- Releases: pushing a `v*.*.*` tag runs `.github/workflows/release.yml`, which builds Linux, macOS (arm64 + x86_64), and Windows and attaches the files to a GitHub release. `install.sh` downloads those assets by name (`snap-linux-x86_64`, `snap-macos-<arch>.zip`); keep the names in sync.
- Root scripts (`install.sh`, `install.ps1`, `snap-trigger.sh`, `install-hotkey.sh`, `setup-mcp.sh`, `snap-doctor.sh`) resolve the repo from their own location and are referenced by absolute path from users' hotkey and MCP configs. Do not move them.

Important: Always use `npx tauri build` or `make build`, never bare `cargo build`. The Tauri build embeds the frontend files into the binary. `cargo build` alone produces a binary with no frontend.
