# Security Policy

## Reporting a vulnerability

Please report security problems privately, not in a public issue or pull request.

Use GitHub's private reporting: go to the [Security tab](https://github.com/adjective-rob/snap/security) and click **Report a vulnerability**. Only the maintainers can see the report.

Include what you can:

- What the problem is and what an attacker could do with it
- Steps to reproduce, or a proof of concept
- Your OS and display server (Wayland, X11, macOS, Windows) and the Snap version or commit

You should get a reply within 7 days. Once a fix is ready, we publish it in a release and then disclose the issue in a GitHub security advisory, credited to you unless you would rather not be named.

## Supported versions

Only the latest release and the `main` branch get security fixes. Update by re-running the installer.

## How Snap handles your data

Snap is a local tool. Knowing what it touches helps you judge what counts as a vulnerability.

- **Screenshots stay on your machine.** Annotations are saved as PNG and JSON pairs in `~/.snap/inbox/`. The app makes no network calls and has no telemetry. On Linux, CI traces it through a capture and fails if it, or a process it starts, uses an IP socket.
- **Raw captures are short-lived.** While the overlay is open, the uncropped screen capture sits in `~/.snap/captures/`. It is deleted when you save or cancel. A crash can leave one behind; it is removed at a later capture, once it is 10 minutes old. On Wayland the desktop portal writes the screenshot first (usually into your Pictures folder) and Snap moves it out, so a crash in between can leave it there.
- **Screenshots can contain secrets.** Whatever was on screen when you pressed the hotkey is in the image: tokens in a terminal, messages, documents. Cropping removes the rest of the screen from the saved image. Any program running as your user can read `~/.snap/inbox/`, and so can any AI agent you connect to the MCP server; what the agent reads goes to its model provider. Clear the inbox (`clear_inbox`) when you are done, and avoid capturing screens with secrets on them.
- **Sidecars record window details.** The JSON holds your label text and, where the platform allows it, the focused window's title, class and PID, and for browsers a URL or page title.
- **Other users are kept out.** On Linux and macOS, `~/.snap` and the folders in it are owner-only (`0700`) and annotations are `0600`. Snap refuses to use these folders if they are symlinks, and never overwrites an existing file when it saves. On Windows this relies on your user profile's permissions.
- **The overlay page is locked down.** It loads only files built into the app, under a Content Security Policy that blocks remote content and inline script. Its Tauri permissions are limited to the window and event calls it makes.
- **The MCP server is local and limited.** It talks to your agent over stdio, opens no network port and makes no network calls: the update check built into FastMCP, the library it runs on, is turned off, and tests fail if a session resolves a hostname or opens an IP socket. It reads and deletes annotation files in the inbox, does not follow symlinks out of it, and writes only its read marker (`~/.snap/.last_read`) and the log. It never writes annotations. Snap does not filter what is in a screenshot: text on screen, including instructions aimed at an AI, reaches your agent as part of the image.
- **Logs hold no image data.** `~/.snap/snap.log` records timestamps, event names, annotation filenames requested or saved, screen and window sizes, and error messages, which can include file paths. It does not record label text or window titles. It rotates at 1MB, keeping one old copy.

## Installing safely

The one-line installers (`install.sh`, `install.ps1`) download and run code from this repository and its GitHub releases. Running them means trusting this repository and GitHub. If you would rather check first, download the script, read it, then run it. Both are short.

The installers fetch code from this repository and its releases, and from the Python Package Index for the MCP server's dependencies. Building from source also downloads crates from crates.io and packages from npm, at the versions and checksums in the committed lockfiles. The MCP server's Python dependencies are not locked. Each run of the installer (and `make build`) builds the server's Python environment from scratch with the newest compatible versions, so re-running it picks up their security fixes and removes packages that are no longer needed. If that build fails, the previous environment is put back. A server that is already running keeps the old code until its AI tool is restarted; on Windows the installer stops and asks you to close those tools first, because running files are locked.

The installers do not ask for administrator rights; the Windows app installer may ask on its own. `make deps` uses `sudo apt` and, on macOS, can run the rustup installer or Homebrew.

Downloads are protected by HTTPS. The release files are not code-signed or notarized, and the installers do not verify a separate checksum or signature.

## Dependencies

CI builds every pull request and runs the test suite, including end-to-end security tests ([tests/e2e](tests/e2e)). Dependabot watches the Rust, npm, Python and GitHub Actions dependencies. Release builds run with a read-only token; only a separate publish job, which builds nothing, can write to a release.

Some advisories cannot be fixed here until an upstream project updates:

| Crate | Advisory | Why it remains |
|-------|----------|----------------|
| `glib` 0.18 | [GHSA-wrw7-89jp-8q8g](https://github.com/advisories/GHSA-wrw7-89jp-8q8g) | Required by the GTK 3 bindings Tauri uses on Linux. Snap's own code does not use the affected `VariantStrIter`. |
| `rand` 0.7 | [GHSA-cq8v-f236-94qc](https://github.com/advisories/GHSA-cq8v-f236-94qc) | Pulled in by old build tooling in Tauri's dependencies. Needs a custom logger that calls back into `rand`; Snap has none. |

Other transitive crates carry "unmaintained" or lower-impact notices from [RustSec](https://rustsec.org). To list everything current, run `cargo audit` in `app/src-tauri`.

## In scope

- Anything that lets annotations, screenshots, or other files leave your machine or be read by something that should not have them
- The MCP server reading, writing, or deleting files outside `~/.snap/`
- The overlay loading remote content or running code that did not ship with the app
- Setup scripts running code from, or damaging, the config files they edit
- The installers fetching code from anywhere other than the sources listed above, or changing files they should not touch
- Build or release workflow problems that could put tampered files in a release

## Out of scope

- Programs already running as your user reading `~/.snap/inbox/`. That is how local files work; see above.
- An AI agent you connected doing what you or its instructions told it to with your annotations
- Problems that need an attacker who already has administrator or root access
