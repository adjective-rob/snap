# Snap

**Visual annotation layer for agentic coding.**

Annotate your screen and feed marked-up screenshots directly into Claude Code (or any MCP-compatible AI agent). See a bug? Circle it, label it, hit enter. Your agent sees exactly what you see.

```
You see a bug  -->  Ctrl+Shift+S  -->  Circle it, type "fix this"  -->  Enter
                                                                          |
                                                            ~/.snap/inbox/
                                                         snap-20260409-040216.png
                                                         snap-20260409-040216.json
                                                                          |
                                              Claude Code reads it via MCP  -->  Fix applied
```

## Install

**Linux or macOS**, one command:

```bash
curl -fsSL https://raw.githubusercontent.com/adjective-rob/snap/main/install.sh | bash
```

**Windows**, in PowerShell:

```powershell
irm https://raw.githubusercontent.com/adjective-rob/snap/main/install.ps1 | iex
```

Then press `Ctrl+Shift+S`, draw, hit Enter, and tell your agent: *"check my latest snap annotation"*. Details in [Quick Start](#quick-start).

Linux is supported; macOS and Windows are best effort, and testers are welcome: see [Platform Status](#platform-status).

---

## How It Works

Snap is two components:

1. **Annotation overlay** (Tauri 2.x, Rust + vanilla JS) — a global-hotkey-triggered fullscreen overlay that captures your screen, lets you draw on it, and saves annotated screenshots + structured metadata to `~/.snap/inbox/`.

2. **MCP server** (Python, fastmcp) — exposes the inbox to AI agents via stdio transport. Claude Code calls `get_latest_annotation()` and sees your marked-up screenshot with structured annotation data.

### The Flow

1. Press `Ctrl+Shift+S` from anywhere
2. Your screen freezes into an annotation canvas
3. Optionally drag to select the region you care about; otherwise the whole screen is kept
4. Circle things, draw arrows, type labels, number issues
5. Hit Enter (or click the green checkmark)
6. Annotated PNG + structured JSON metadata drops into `~/.snap/inbox/`
7. In Claude Code: "check my latest snap annotation"
8. Claude Code reads the image and metadata, understands what you marked, makes the fix

### What Gets Saved

Every save produces a matched pair:

**`snap-{timestamp}.png`** — Your screen capture with all annotations composited directly into the image. What you drew is what the agent sees.

**`snap-{timestamp}.json`** — Structured metadata:
```json
{
  "timestamp": "2026-04-09T04:02:15.897Z",
  "source": {
    "window_title": "localhost:3000/dashboard - Brave",
    "window_class": "Brave-browser",
    "pid": 12345,
    "session_type": "x11",
    "display": "primary",
    "resolution": [3840, 2160],
    "capture_size": [3840, 2160],
    "crop": { "x": 1200, "y": 400, "w": 1600, "h": 900 }
  },
  "image_size": [1600, 900],
  "coordinate_space": "image_pixels",
  "annotations": [
    {
      "type": "circle",
      "center": [340, 220],
      "radius": [45, 45],
      "color": "#FF3B30",
      "label": null
    },
    {
      "type": "text",
      "position": [350, 310],
      "content": "fix this alignment",
      "font_size": 32,
      "color": "#FF3B30"
    }
  ],
  "image_filename": "snap-20260409-040215.png"
}
```

All annotation coordinates and sizes are in pixels of the saved PNG (`image_size`), so an agent can locate them directly in the image. `capture_size` is the raw screen capture and `crop` is the region of it that was selected (`null` when the whole screen was kept). `session_type` is `x11`, `wayland`, `macos`, or `windows`; on Wayland the window fields are always `null` because the compositor does not expose the focused window.

---

## Annotation Tools

| Tool | Shortcut | Description |
|------|----------|-------------|
| Select region | `S` | Drag to choose the region to export; everything outside is dimmed. Click without dragging to go back to the whole screen. Active when the overlay opens on Linux and Windows. |
| Circle | `C` | Click-drag to draw ellipses. Shift constrains to circle. |
| Rectangle | `R` | Click-drag to draw boxes. Shift constrains to square. 10% fill for visibility. |
| Arrow | `A` | Click start, drag to end. Arrowhead on the endpoint. |
| Freehand | `F` | Click-drag to draw smoothed paths. Quadratic curve interpolation. |
| Text | `T` | Click to place a label. Type your instruction. Enter to confirm. |
| Numbered Marker | `N` | Click to place auto-incrementing circled numbers (1, 2, 3...). |

### Controls

| Key | Action |
|-----|--------|
| `Ctrl+Shift+S` | Open annotation overlay (global, works from any app) |
| `D` | Toggle dim layer (darkens background for contrast) |
| `Ctrl+Z` | Undo last annotation |
| `Enter` | Save annotated screenshot and close |
| `Escape` | Abort the shape or region being dragged; otherwise discard and close |

### Toolbar

- **6 color swatches**: Red (default), Blue, Green, Yellow, White, Black
- **3 stroke widths**: Thin (2px), Medium (4px, default), Thick (6px)
- **Draggable**: Grab the handle on the left to reposition the toolbar
- **Dim toggle**: Adds a dark overlay behind annotations for readability on busy screens
- **Undo / Clear**: Remove the last annotation, or all of them
- **Save**: The green checkmark, same as `Enter`

---

## Quick Start

One command on Linux or macOS:

```bash
curl -fsSL https://raw.githubusercontent.com/adjective-rob/snap/main/install.sh | bash
```

It clones the repo to `~/.local/share/snap-annotate`, downloads the prebuilt app from the latest [release](https://github.com/adjective-rob/snap/releases) (or builds from source if there is none for your platform), sets up the hotkey, and registers the MCP server with Claude Code, Claude Desktop, Cursor, and Windsurf. Re-run it to update. On Windows, use `install.ps1` instead (see [Windows](#windows)).

Or from a clone, step by step:

```bash
# Install system deps (Ubuntu/Debian)
make deps

# Build the app + MCP server, then wire up the hotkey for your session:
#   Wayland (GNOME) -> registers a custom keybinding that runs snap-trigger.sh
#   X11             -> installs the tray app as a user service
make install

# Register with all your AI tools (Claude Code, Claude Desktop, Cursor, Windsurf)
./setup-mcp.sh

# Check the whole install: capture tool, display, hotkey, MCP
./snap-doctor.sh
```

Press `Ctrl+Shift+S`, draw (drag a region first if you only want part of the screen), hit Enter. Then tell your agent: *"check my latest snap annotation"*

To use a different key: `SNAP_HOTKEY='<Super><Shift>s' make hotkey`. Sway and Hyprland users bind a key to `snap-trigger.sh` by hand; `make hotkey` prints the line.

For detailed Linux setup instructions, see **[SETUP.md](SETUP.md)**. macOS and Windows are covered below.

---

## macOS Quick Install

`install.sh` above does all of this for you. By hand:

```bash
# 1) Build app
make build

# 2) Install into /Applications
cp -R app/src-tauri/target/release/bundle/macos/snap.app /Applications/

# 3) Launch
open -a /Applications/snap.app
```

First run:
- Press `Ctrl+Shift+S` once to trigger permission prompts.
- Allow Screen Recording/Automation/Accessibility if asked.

To start Snap on every login, run `make install` after copying the app: it installs a LaunchAgent (`~/Library/LaunchAgents/com.adjective.snap.plist`) that opens `/Applications/snap.app` in the background. Then run `./setup-mcp.sh` to register the MCP server.

If permissions get stuck:

```bash
tccutil reset All com.adjective.snap
open -a /Applications/snap.app
```

---

## Windows

Snap runs as a tray app on Windows with the same `Ctrl+Shift+S` hotkey. To install or update it, run this in PowerShell:

```powershell
irm https://raw.githubusercontent.com/adjective-rob/snap/main/install.ps1 | iex
```

It installs the latest Windows release, keeps the checkout under `%LOCALAPPDATA%\snap-annotate`, sets up the MCP server, registers it with Claude Code, Claude Desktop, Cursor, and Windsurf if they are installed, and creates a Startup shortcut. Re-run it to update, with those AI tools closed: Windows locks the MCP server's files while it runs, and the script stops without changing them if it is. Existing client settings are preserved; invalid JSON is reported without overwriting the file. It needs Git and either `uv` or Python 3.11+.

To build from source instead, use the Tauri CLI (needs Rust, Node.js, and the WebView2 runtime that ships with Windows 11):

```powershell
cd app
npm ci
npx tauri build
```

The NSIS installer lands in `app\src-tauri\target\release\bundle\nsis\`.

---

## Example Workflow

You're vibe engineering a web app. You open it in the browser, scroll through, and spot three issues.

**1. Snap the bugs** (takes ~15 seconds total)

```
Ctrl+Shift+S  →  circle the broken button, type "this should be blue"  →  Enter
Ctrl+Shift+S  →  arrow at the spacing gap, type "16px here"            →  Enter
Ctrl+Shift+S  →  number markers 1, 2, 3 on misaligned cards            →  Enter
```

Each save drops a PNG+JSON pair into `~/.snap/inbox/`. Three screenshots, three pairs.

**2. Tell your agent** (one prompt)

```
> fix the frontend issues I just annotated
```

If your CLAUDE.md has the Snap awareness instructions (see [SETUP.md](SETUP.md#add-snap-awareness-to-claudemd)), the agent automatically calls `check_new_annotations()` at the start of any UI task. It sees 3 new annotations, reads all 3 images and metadata, and starts fixing.

Without the CLAUDE.md instructions, just say:

```
> check my snap annotations and fix all of them
```

**3. Agent reads and fixes**

The agent calls `list_annotations(3)`, gets back:
- Screenshot 1: red circle on a button + text "this should be blue"
- Screenshot 2: red arrow at a gap + text "16px here"
- Screenshot 3: numbered markers on 3 misaligned cards

It reads each image, sees exactly what you circled, and applies the fixes.

**4. Clear the inbox**

After verifying the fixes:

```
> looks good, clear the snap inbox
```

The agent calls `clear_inbox()`. The queue is empty, ready for the next round.

**The inbox is a conveyor belt, not a filing cabinet.** Annotations go in, the agent processes them, you clear it.

---

## MCP Tools

The MCP server exposes 5 tools to any MCP-compatible AI agent:

| Tool | Description |
|------|-------------|
| `check_new_annotations()` | Are there new annotations since the agent last checked? Returns count and filenames. |
| `get_latest_annotation(include_image=true)` | Get the most recent annotation's metadata, with the annotated PNG attached as an image content block. |
| `list_annotations(last_n, include_image=false)` | List the N most recent annotations with metadata; optionally attach their images. |
| `get_annotation(filename, include_image=true)` | Get a specific annotation by its filename (without extension). |
| `clear_inbox()` | Delete all processed annotations from the inbox. |

Screenshots are returned as MCP `image` content blocks, which clients pass to the model as vision input at a few thousand tokens per image. Every result also carries `image_path` so agents with file access (Claude Code) can read the PNG directly. Images larger than `max_image_bytes` (default 5 MB) are not attached and a warning says so.

### How Agents Interpret Annotations

The following conventions are documented in your `CLAUDE.md` so agents know the visual language:

- **Red circles/rectangles** = "this area has a problem"
- **Arrows** = "this should move/connect there"
- **Text labels** = literal instructions ("fix this", "16px gap", "wrong color")
- **Numbered markers** = ordered list of issues (fix #1 first, then #2, etc.)
- **Freehand marks** = emphasis, "look at this general area"

---

## Architecture

```
snap/
  app/                      Tauri 2.x annotation overlay
    src/                    Vanilla HTML/CSS/JS frontend
      index.html            Toolbar + canvas markup
      main.js               Drawing engine, save logic, DPI handling
      export-scale.mjs      Window-to-image coordinate math (crop, layout, sidecar)
      export-scale.test.mjs Tests for the above (node --test)
      styles.css            Toolbar styling, animations
    src-tauri/              Rust backend
      src/
        main.rs             App lifecycle (tray mode on X11/macOS/Windows, overlay mode on Wayland)
        lib.rs              Screen capture, window context, save handler, logging
      Cargo.toml            Rust dependencies
      tauri.conf.json       App identifier, frontend path
      Info.plist            macOS usage descriptions, hides the Dock icon
      capabilities/         Tauri 2 permission definitions
      icons/                Tray icon
    package.json            Node dependencies (@tauri-apps/api, @tauri-apps/cli)

  mcp-server/               Python MCP server
    server.py               5 tools: check, get_latest, list, get, clear
    tests/                  Tool-level tests through an in-memory MCP client
    pyproject.toml          Package metadata + fastmcp dependency
    .venv/                  Python virtual environment (created during setup)

  install.sh                One-command installer (Linux, macOS): prebuilt app or source build
  install.ps1               One-command installer (Windows): release installer, MCP setup, Startup shortcut
  snap-trigger.sh           Hotkey trigger script (Wayland): launches one overlay
  install-hotkey.sh         Registers the GNOME keybinding (keeps other shortcuts)
  setup-mcp.sh              Registers the MCP server with Claude Code, Claude Desktop, Cursor, Windsurf
  snap-doctor.sh            Checks capture tool, display, hotkey, MCP registration
  snap.service              systemd user service (X11 tray mode)
  snap.plist                launchd agent template (macOS, installed by make install)
  tests/e2e/                End-to-end tests: the real app on X11 and Wayland, in a container
  .github/workflows/        CI for pull requests; release build for Linux, macOS, Windows on v*.*.* tags
  Makefile                  Build, install, hotkey, doctor, start/stop commands
  CLAUDE.md                 Project instructions for Claude Code
  SETUP.md                  Detailed setup guide (Linux)
  LICENSE                   MIT
```

### Tests

```bash
node --test app/src/export-scale.test.mjs
cd mcp-server && .venv/bin/python -m unittest discover -s tests
tests/e2e/run.sh app/src-tauri/target/release/snap   # drives the real app in Docker
```

The full list, and what still needs checking by hand, is in [CONTRIBUTING.md](CONTRIBUTING.md).

### Platform Status

Platforms come in two tiers:

- **Supported:** CI drives the real app end to end, and those tests must pass before a change is merged.
- **Best effort:** CI builds the app and runs its unit tests, and those must pass too, but nothing automated opens the app. Releases do not wait for a hand test, so a release may have problems there that nobody has seen yet. Reports and fixes are welcome.

| Platform | Tier | Tested in CI | Needs testing by hand |
|----------|------|--------------|-----------------------|
| Linux | Supported | Build, unit tests, and the real app end to end on X11 and on Wayland (sway, with a stubbed portal) | GNOME's real portal and its permission prompt, HiDPI, multiple monitors |
| macOS | Best effort | Build (Apple silicon and Intel) and unit tests | **The app itself**, especially window context: [checklist (#24)](https://github.com/adjective-rob/snap/issues/24) |
| Windows | Best effort | Installer build, unit tests, and `install.ps1`'s config merging and environment rebuild | **The app itself**, its installer, and `install.ps1` end to end: [checklist (#25)](https://github.com/adjective-rob/snap/issues/25) |

Both checklists were written for v0.2.0-rc.2, which has the same code as v0.2.0.

Known issue on Linux (X11): Snap occasionally crashes while the overlay is closing ([#27](https://github.com/adjective-rob/snap/issues/27)).

### Platform Support

| Platform | Screen Capture | Window Context | Global Hotkey |
|----------|---------------|----------------|---------------|
| Linux X11 | `scrot` | `xdotool` (title, class, PID) | Tauri global-shortcut plugin (tray mode) |
| Linux Wayland (GNOME) | XDG desktop portal, then `gnome-screenshot` | Not available | GNOME custom keybinding → `snap-trigger.sh` |
| Linux Wayland (wlroots) | XDG desktop portal, then `grim` | Not available | Compositor keybinding → `snap-trigger.sh` |
| macOS | `screencapture` | AppleScript (title, URL, PID) | Tauri global-shortcut plugin (tray mode) |
| Windows | `screenshots` crate | Win32 `GetForegroundWindow` (title, class, PID) | Tauri global-shortcut plugin (tray mode) |

The capture system tries tools in order of preference and falls back gracefully. On Wayland it asks the XDG desktop portal first, then tries `gnome-screenshot`, `grim`, and `scrot`, each with a timeout. The portal is required on GNOME 50 and later (Ubuntu 26.04), where `gnome-screenshot` is no longer allowed to capture the screen. On Windows, capture goes through the cross-platform `screenshots` crate and window context is read from the Win32 foreground window.

### HiDPI / 4K Display Support

Snap correctly handles high-DPI displays. The canvas renders at physical pixel resolution for crisp annotations, while all drawing coordinates use logical pixels. The capture is shown 1:1 (letterboxed if it is larger than the window) and stays where it is: selecting a region dims everything outside it rather than zooming it, so the screen never jumps or blurs. One transform maps window coordinates onto native capture pixels for both the composited PNG and the sidecar coordinates. The saved PNG is the selected region at the capture's native resolution; selecting a region on a 4K display is the way to keep full pixel detail while staying under the size at which vision models downscale images.

On Linux the overlay starts the screen capture the moment the process launches, in parallel with the webview, and the window is shown only once the capture is decoded, so the first frame you see is your screen.

---

## Data & Privacy

- All data stays local. Screenshots are saved to `~/.snap/inbox/` and nowhere else.
- The MCP server works over stdio. It reads and deletes annotations and never writes them.
- No network calls, no telemetry, no cloud, from the app or the MCP server; tests trace both. Your AI agent does send the annotations it reads to its model provider.
- The screen capture uses your system's native screenshot path (the XDG desktop portal, `gnome-screenshot`, `scrot`, or `grim` on Linux; `screencapture` on macOS; the `screenshots` crate on Windows).
- Log file at `~/.snap/snap.log` (auto-rotates at 1MB). Contains timestamps, event names, annotation filenames, screen sizes and errors, no image data.
- Found a security problem? Report it privately; see [SECURITY.md](SECURITY.md).

---

## Built By

[Rob Murtha — Adjective LLC](https://adjective.us)

### Contributors

New contributors are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). Changes are listed in [CHANGELOG.md](CHANGELOG.md).

- Alec Lucas — macOS port
- Harshit Nagila — Windows installer
- TangoKiloA — Windows support (screen capture, window context, tray)

## License

MIT — see [LICENSE](LICENSE).
