# Contributing to Snap

Bug reports, fixes and platform testing are welcome. For anything large, open an issue first so we can agree on the approach.

**Security problems:** do not open an issue or pull request. Report them privately; see [SECURITY.md](SECURITY.md).

## Set up

You need Rust 1.88+, Node.js 18+, Python 3.11+ and [uv](https://astral.sh/uv). On Ubuntu/Debian, `make deps` installs the system libraries.

```bash
make build      # app + MCP server
make dev        # run the app in dev mode
```

Build the app with `make build` or `npx tauri build`, never bare `cargo build`: only the Tauri build embeds the frontend.

## Test

```bash
node --test app/src/export-scale.test.mjs                      # coordinate math
(cd mcp-server && .venv/bin/python -m unittest discover -s tests)  # MCP server, setup-mcp.sh
(cd app/src-tauri && cargo test --locked)                      # file handling
pwsh -File tests/install-windows.ps1                           # Windows installer (on Windows)
tests/e2e/run.sh app/src-tauri/target/release/snap             # end to end (Docker)
```

The end-to-end tests run the real binary in a container with no network, on Xvfb and on headless sway, with real input events. They never touch your desktop or your `~/.snap`. Pass name filters to run a subset: `tests/e2e/run.sh path/to/snap wl_ sec_`. To hunt a failure that only happens sometimes, repeat the chosen tests and count: `tests/e2e/run.sh path/to/snap --repeat 200 x11_escape`.

| Prefix | Covers |
|--------|--------|
| `x11_` | Capture, every tool, crop, undo, cancel, window context, tray and hotkey |
| `wl_` | Portal capture (against a stub), denial and bad replies, `grim` fallback, crop and text |
| `sec_` | File permissions, symlink refusal, no IP sockets, hand-off to the MCP server |

### What the tests cannot cover

Check these by hand when a change could affect them, and say in the pull request what you tried:

- **GNOME's real portal**, including its permission prompt, and HiDPI or multi-monitor setups.
- **macOS and Windows behavior.** CI compiles both and runs unit tests, but does not drive the app. Try the hotkey, capture, each tool, save and cancel.

## Updating dependencies

Tauri's CLI refuses to build if the `tauri` crate and `@tauri-apps/api` differ in minor version, so update them in one pull request:

```bash
(cd app/src-tauri && cargo update -p tauri --precise X.Y.Z)
(cd app && npm install --package-lock-only @tauri-apps/api@X.Y.Z && git checkout package.json && npm install --package-lock-only)
```

Cargo may pair that `tauri` with newer internal crates (`tauri-runtime`, `tauri-runtime-wry`, `tauri-utils`, `tauri-build`, `tauri-codegen`, `tauri-macros`). Pin each to the version that Tauri release asks for with `cargo update -p NAME --precise VERSION`, then run the end-to-end tests.

Do not bump `glib` or `gio` on their own: they must match the versions in Tauri's GTK stack.

## Pull requests

- One topic per pull request, with short, direct commit messages.
- Add a test that fails without your change. For bugs in the overlay, that usually means `tests/e2e/run.py`.
- Update `CHANGELOG.md` under *Unreleased*, and `SECURITY.md` if what Snap reads, writes, logs or downloads changes.
- CI must pass.

Conventions (naming, paths, logging) are in [CLAUDE.md](CLAUDE.md). Contributions are under the [MIT license](LICENSE).

## Releases (maintainers)

1. Run the Release workflow manually on `main`. It builds every platform and publishes nothing.
2. Move *Unreleased* in `CHANGELOG.md` under the new version and update the version in `tauri.conf.json`, `Cargo.toml`, `package.json` and `pyproject.toml`.
3. Push a `vX.Y.Z-rc.N` tag. It publishes a prerelease, which the installers ignore.
4. Try the prerelease on Linux, and ask for hand tests on macOS and Windows. Those are best effort (see [Platform Status](README.md#platform-status)), so a release does not wait for them, but a problem someone reports is fixed or listed as a known issue first. Then push `vX.Y.Z`.
