#!/usr/bin/env python3
"""End-to-end tests: drive the real Snap binary with real input events.

Runs inside the container built by tests/e2e/Dockerfile (see run.sh). Every
test gets a fresh HOME, so nothing is shared between tests.
"""
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

from PIL import Image, ImageDraw

SNAP = os.environ.get("SNAP_BIN", "/snap-bin/snap")
W, H = 1280, 800
OUT = Path(os.environ.get("E2E_OUT", "/tmp/e2e-out"))
RED = (255, 59, 48)


def wait_for(what, cond, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        value = cond()
        if value:
            return value
        time.sleep(0.1)
    raise AssertionError(f"timed out waiting for {what}")


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)


def mode(path):
    return stat.S_IMODE(os.lstat(path).st_mode)


def near(a, b, tol=3):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


class Desktop:
    """One display server plus a fresh HOME and session bus."""

    def __init__(self):
        self.home = Path(tempfile.mkdtemp(prefix="snaphome-"))
        self.run = Path(tempfile.mkdtemp(prefix="snaprun-"))
        self.run.chmod(0o700)
        self.procs = []
        self.env = {
            "HOME": str(self.home), "PATH": os.environ["PATH"], "LANG": "C.UTF-8",
            "XDG_RUNTIME_DIR": str(self.run), "NO_AT_BRIDGE": "1",
            "LIBGL_ALWAYS_SOFTWARE": "1", "WEBKIT_DISABLE_DMABUF_RENDERER": "1",
            # WebKit's own sandbox needs user namespaces, which containers deny.
            "WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS": "1",
        }
        addr = f"unix:path={self.run}/bus"
        self.spawn(["dbus-daemon", "--session", "--nofork", f"--address={addr}"])
        wait_for("session bus", lambda: (self.run / "bus").exists())
        self.env["DBUS_SESSION_BUS_ADDRESS"] = addr

    def spawn(self, cmd, **kw):
        log = open(self.run / f"{len(self.procs)}.log", "wb")
        p = subprocess.Popen(cmd, env=self.env, stdout=log, stderr=log,
                             start_new_session=True, **kw)
        self.procs.append(p)
        return p

    def sh(self, *cmd):
        return subprocess.run(cmd, env=self.env, check=True, capture_output=True,
                              text=True, timeout=20).stdout

    def close(self):
        for p in reversed(self.procs):
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            p.wait()
        shutil.rmtree(self.home, ignore_errors=True)
        shutil.rmtree(self.run, ignore_errors=True)

    # ----- Snap -----
    @property
    def snap(self):
        return self.home / ".snap"

    def log(self):
        p = self.snap / "snap.log"
        return p.read_text() if p.exists() else ""

    def start(self, *args, frames=1, wrap=()):
        seen = self.log().count("[ui] timing:")
        p = self.spawn([*wrap, SNAP, *args])
        wait_for("first frame", lambda: self.log().count("[ui] timing:") >= seen + frames
                 or self._died(p))
        time.sleep(0.5)
        return p

    def _died(self, p):
        if p.poll() is not None:
            raise AssertionError(f"snap exited early ({p.returncode})")

    def sidecars(self):
        return sorted((self.snap / "inbox").glob("*.json"))

    def saved(self, n=1):
        wait_for(f"{n} saved annotation(s)", lambda: len(self.sidecars()) >= n)
        j = self.sidecars()[-1]
        time.sleep(0.2)
        data = json.loads(j.read_text())
        png = j.with_suffix(".png")
        check(data["image_filename"] == png.name, "sidecar names the wrong image")
        return data, Image.open(png).convert("RGB"), png, j

    def exited(self, p):
        wait_for("snap to exit", lambda: p.poll() is not None)
        check(p.returncode == 0, f"exit code {p.returncode}")
        # Its webview helper processes must not outlive it.
        wait_for("webview processes to exit", lambda: not self.webview_processes(), timeout=10)

    def webview_processes(self):
        out = subprocess.run(["pgrep", "-a", "-f", "WebKit(Web|Network|GPU)Process"],
                             capture_output=True, text=True).stdout
        return out.strip()

    def drag(self, x1, y1, x2, y2):
        # Settle first: a press in the same instant as the pointer entering the
        # window can be lost.
        self.move(x1 - 5, y1 - 5); time.sleep(0.2)
        self.move(x1, y1); time.sleep(0.1)
        self.press(True)
        for i in range(1, 9):
            self.move(x1 + (x2 - x1) * i // 8, y1 + (y2 - y1) * i // 8)
        self.press(False); time.sleep(0.15)

    def click(self, x, y):
        self.move(x, y); self.press(True); self.press(False); time.sleep(0.15)


class X11(Desktop):
    def __init__(self):
        super().__init__()
        d = next(n for n in range(50, 150) if not os.path.exists(f"/tmp/.X11-unix/X{n}"))
        self.env["DISPLAY"] = f":{d}"
        self.display = d
        self.spawn(["Xvfb", f":{d}", "-screen", "0", f"{W}x{H}x24", "-nolisten", "tcp"])
        wait_for("Xvfb", lambda: os.path.exists(f"/tmp/.X11-unix/X{d}"))
        self.spawn(["openbox"])
        time.sleep(0.5)
        self.sh("xsetroot", "-solid", "#204060")

    def close(self):
        super().close()
        # Xvfb is killed, so it leaves its socket and lock behind. Remove them,
        # or a long --repeat run uses up the display numbers.
        for leftover in (f"/tmp/.X11-unix/X{self.display}", f"/tmp/.X{self.display}-lock"):
            try:
                os.unlink(leftover)
            except OSError:
                pass

    def move(self, x, y):
        self.sh("xdotool", "mousemove", str(x), str(y)); time.sleep(0.02)

    def press(self, down):
        self.sh("xdotool", "mousedown" if down else "mouseup", "1"); time.sleep(0.03)

    def key(self, k):
        self.sh("xdotool", "key", k); time.sleep(0.15)

    def type(self, text):
        self.sh("xdotool", "type", "--delay", "30", text); time.sleep(0.2)


class Wayland(Desktop):
    def __init__(self, portal=None):
        super().__init__()
        self.env.update(WLR_BACKENDS="headless", WLR_LIBINPUT_NO_DEVICES="1",
                        WLR_RENDERER="pixman", XDG_SESSION_TYPE="wayland", GDK_BACKEND="wayland",
                        SWAYSOCK=str(self.run / "sway.sock"))
        cfg = self.run / "sway.cfg"
        cfg.write_text(f"output HEADLESS-1 resolution {W}x{H} position 0 0\n"
                       "output * bg #204060 solid_color\nxwayland disable\n"
                       "default_border none\nfocus_follows_mouse no\n")
        self.spawn(["sway", "-c", str(cfg)])
        sock = wait_for("sway", lambda: next((p for p in self.run.glob("wayland-*")
                                              if not p.name.endswith(".lock")), None))
        wait_for("sway ipc", lambda: (self.run / "sway.sock").exists())
        self.env["WAYLAND_DISPLAY"] = sock.name
        time.sleep(1)
        # Keep one keyboard and one pointer plugged in. The seat has neither, and
        # a device that comes and goes with each call loses events.
        self.spawn(["wtype", "-s", "3600000", "-k", "Escape"])
        self.mouse = subprocess.Popen(["python3", "/opt/e2e/pointer.py", str(W), str(H)], text=True,
                                      env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      start_new_session=True)
        self.procs.append(self.mouse)
        check(self.mouse.stdout.readline() == "ready\n", "virtual pointer did not start")
        time.sleep(0.5)
        if portal:
            self.shot = self.run / "shot.png"
            Image.new("RGB", (W, H), (10, 120, 30)).save(self.shot)
            p = self.spawn(["python3", "/opt/e2e/portal_stub.py", portal, str(self.shot)])
            log = self.run / f"{len(self.procs) - 1}.log"
            wait_for("portal stub", lambda: b"ready" in log.read_bytes() or self._died(p))

    def move(self, x, y):
        self.mouse_do(f"move {x} {y}")

    def press(self, down):
        self.mouse_do("down" if down else "up")

    def mouse_do(self, cmd):
        self.mouse.stdin.write(cmd + "\n")
        self.mouse.stdin.flush()
        check(self.mouse.stdout.readline() == "ok\n", "virtual pointer died")
        time.sleep(0.03)

    def key(self, k):
        self.sh("wtype", "-k", k); time.sleep(0.2)

    def type(self, text):
        self.sh("wtype", "-d", "30", text); time.sleep(0.2)


TESTS = []


def test(factory):
    def deco(fn):
        TESTS.append((fn.__name__, factory, fn))
        return fn
    return deco


# ----- X11, single-shot overlay -----

@test(X11)
def x11_plain_save_is_the_raw_capture(d):
    p = d.start("--overlay-mode")
    check(d.webview_processes(), "no webview process found while open: exited() checks nothing")
    d.key("Return")
    data, img, png, j = d.saved()
    d.exited(p)
    check(img.size == (W, H), f"image is {img.size}")
    check(img.getpixel((640, 700)) == (0x20, 0x40, 0x60), f"pixel {img.getpixel((640, 700))}")
    check(data["annotations"] == [] and data["source"]["crop"] is None, "unexpected content")
    check(data["source"]["session_type"] == "x11", "session type")


@test(X11)
def x11_every_tool_is_saved_where_it_was_drawn(d):
    p = d.start("--overlay-mode")
    d.key("c"); d.drag(200, 200, 300, 280)
    d.key("r"); d.drag(400, 200, 520, 290)
    d.key("a"); d.drag(600, 200, 720, 300)
    d.key("f"); d.drag(800, 200, 900, 300)
    d.key("n"); d.click(300, 500); d.click(400, 500)
    d.key("t"); d.click(500, 500); d.type("fix this"); d.key("Return")
    d.key("Return")
    data, img, png, j = d.saved()
    d.exited(p)
    a = data["annotations"]
    check([x["type"] for x in a] == ["circle", "rect", "arrow", "freehand", "marker", "marker", "text"],
          f"types {[x['type'] for x in a]}")
    check(near(a[0]["center"], (250, 240)) and near(a[0]["radius"], (50, 40)), f"circle {a[0]}")
    check([m["number"] for m in a[4:6]] == [1, 2], "marker numbers")
    check(near(a[4]["position"], (300, 500)), f"marker {a[4]}")
    check(a[6]["content"] == "fix this", f"text {a[6]}")
    check(img.getpixel((288, 506))[0] > 200, "marker 1 not painted")
    check(near(img.getpixel((400, 245)), RED, 30), f"rect edge {img.getpixel((400, 245))}")


@test(X11)
def x11_region_crops_image_and_coordinates(d):
    p = d.start("--overlay-mode")
    d.drag(200, 300, 800, 700)
    d.drag(300, 400, 400, 500)
    d.key("Return")
    data, img, png, j = d.saved()
    d.exited(p)
    check(near(img.size, (600, 400)), f"image {img.size}")
    check(list(img.size) == data["image_size"], "image_size disagrees with the PNG")
    c = data["source"]["crop"]
    check(near((c["x"], c["y"]), (200, 300)), f"crop {c}")
    check(near(data["annotations"][0]["center"], (150, 150)), f"{data['annotations']}")


@test(X11)
def x11_undo_removes_the_last_mark(d):
    p = d.start("--overlay-mode")
    d.key("n"); d.click(300, 500); d.click(400, 500); d.key("ctrl+z"); d.click(500, 500)
    d.key("Return")
    a = d.saved()[0]["annotations"]
    d.exited(p)
    check([m["number"] for m in a] == [1, 2], f"numbers {a}")
    check(near(a[1]["position"], (500, 500)), f"{a[1]}")


@test(X11)
def x11_escape_discards_everything(d):
    p = d.start("--overlay-mode")
    d.key("n"); d.click(300, 500); d.key("Escape")
    d.exited(p)
    check(not list(d.snap.glob("inbox/*")), "something was saved")
    check(not list(d.snap.glob("captures/*")), "raw capture left behind")


@test(X11)
def x11_typed_shortcuts_stay_in_the_text_field(d):
    p = d.start("--overlay-mode")
    d.key("t"); d.click(500, 500); d.type("scarfdnt"); d.key("Return"); d.key("Return")
    a = d.saved()[0]["annotations"]
    d.exited(p)
    check([x["type"] for x in a] == ["text"] and a[0]["content"] == "scarfdnt", f"{a}")


@test(X11)
def x11_markup_in_a_label_is_only_text(d):
    label = "<img src=x onerror=document.title=1>"
    p = d.start("--overlay-mode")
    d.key("t"); d.click(300, 500); d.type(label); d.key("Return"); d.key("Return")
    a = d.saved()[0]["annotations"]
    d.exited(p)
    check(a[0]["content"] == label, f"{a}")


@test(X11)
def x11_window_context_is_recorded(d):
    d.spawn(["xterm", "-T", "My Project", "-geometry", "40x10+10+10"])
    wait_for("xterm", lambda: subprocess.run(["xdotool", "search", "--name", "My Project"],
                                             env=d.env, capture_output=True).stdout)
    time.sleep(0.5)
    p = d.start("--overlay-mode")
    d.key("Return")
    src = d.saved()[0]["source"]
    d.exited(p)
    check(src["window_title"] == "My Project", f"{src}")


# ----- X11, tray -----

@test(X11)
def x11_tray_hotkey_rearms_and_is_single_instance(d):
    p = d.spawn([SNAP])
    wait_for("tray ready", lambda: "snap ready" in d.log() or d._died(p))
    for n in (1, 2):
        time.sleep(0.5)
        d.key("ctrl+shift+s")
        wait_for("overlay", lambda: d.log().count("[ui] timing:") >= n)
        time.sleep(0.5)
        d.key("Return")
        d.saved(n)
        wait_for("overlay to close", lambda: d.log().count("overlay closed") >= n)
    second = d.spawn([SNAP])
    second.wait(timeout=20)
    check(second.returncode >= 0, f"second tray was killed by signal {-second.returncode}")
    check("another instance is already running" in d.log(), "second tray was not refused")
    check(p.poll() is None, "tray died")


# ----- Security -----

@test(X11)
def sec_files_are_owner_only_and_raw_capture_is_removed(d):
    p = d.start("--overlay-mode")
    raw = list(d.snap.glob("captures/*.png"))
    check(len(raw) == 1, f"captures while open: {raw}")
    d.key("Return")
    _, _, png, j = d.saved()
    d.exited(p)
    for path, want in ((d.snap, 0o700), (d.snap / "inbox", 0o700), (d.snap / "captures", 0o700),
                       (png, 0o600), (j, 0o600)):
        check(mode(path) == want, f"{path} is {oct(mode(path))}")
    check(not list(d.snap.glob("captures/*")), "raw capture left behind")


@test(X11)
def sec_symlinked_capture_dir_is_refused(d):
    target = d.home / "elsewhere"
    target.mkdir(); d.snap.mkdir(mode=0o700)
    (d.snap / "captures").symlink_to(target)
    p = d.spawn([SNAP, "--overlay-mode"])
    wait_for("refusal", lambda: p.poll() is not None)
    check(p.returncode >= 0, f"killed by signal {-p.returncode}")
    check(not list(target.iterdir()), "capture written through the link")
    check(not list(d.snap.glob("inbox/*")), "something was saved")


@test(X11)
def sec_symlinked_inbox_is_refused(d):
    target = d.home / "elsewhere"
    target.mkdir(); d.snap.mkdir(mode=0o700)
    (d.snap / "inbox").symlink_to(target)
    p = d.start("--overlay-mode")
    d.key("Return"); time.sleep(1.5)
    check(not list(target.iterdir()), "annotation written through the link")
    d.key("Escape")
    d.exited(p)


@test(X11)
def sec_no_internet_sockets(d):
    """The privacy claim: Snap and its webview processes open no IP connections."""
    trace = d.run / "trace"
    p = d.start("--overlay-mode", wrap=("strace", "-f", "-qq", "-e", "trace=connect,bind,sendto",
                                        "-o", str(trace)))
    d.key("n"); d.click(300, 500); d.key("Return")
    d.saved()
    d.exited(p)
    text = trace.read_text(errors="replace")
    check("AF_UNIX" in text, "trace captured nothing, so this proves nothing")
    inet = [line for line in text.splitlines() if re.search(r"AF_INET6?\b", line)]
    check(not inet, "IP sockets used:\n" + "\n".join(inet[:5]))


@test(X11)
def sec_saved_annotation_reaches_the_mcp_server(d):
    p = d.start("--overlay-mode")
    d.key("n"); d.click(300, 500); d.key("Return")
    _, _, png, j = d.saved()
    d.exited(p)
    secret = d.home / "secret.png"
    Image.new("RGB", (4, 4)).save(secret)
    (d.snap / "inbox" / "snap-99999999-000000-000.json").symlink_to(secret)
    code = ("import asyncio,json,server\nfrom fastmcp import Client\n"
            "async def m():\n"
            "  async with Client(server.mcp) as c:\n"
            "    r=await c.call_tool('get_latest_annotation',{})\n"
            "    print(json.dumps([[b.type for b in r.content], r.structured_content]))\n"
            "asyncio.run(m())")
    out = subprocess.run(["/opt/venv/bin/python", "-c", code], cwd="/opt/mcp-server", env=d.env,
                         capture_output=True, text=True, timeout=60)
    check(out.returncode == 0, out.stderr[-800:])
    types, data = json.loads(out.stdout.strip().splitlines()[-1])
    check(types == ["text", "image"], f"content {types}")
    check(data["filename"] == j.stem, f"served {data['filename']}")
    check(data.get("skipped"), "planted symlink was not reported")


@test(X11)
def sec_mcp_server_no_internet_sockets(d):
    """The same claim for the MCP server: a stdio session creates no IP socket
    and leaves nothing in the home directory outside ~/.snap."""
    trace = d.run / "mcp-trace"
    home = d.run / "mcp-home"  # its own, so the desktop's cache files do not count
    home.mkdir()
    msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
                "protocolVersion": "2025-06-18", "capabilities": {},
                "clientInfo": {"name": "e2e", "version": "0"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
             "params": {"name": "check_new_annotations", "arguments": {}}}]
    p = subprocess.Popen(["strace", "-f", "-qq", "-e", "trace=execve,socket,connect,bind,sendto",
                          "-o", str(trace), "/opt/venv/bin/python", "/opt/mcp-server/server.py"],
                         env=dict(d.env, HOME=str(home)), cwd="/opt/mcp-server", text=True,
                         stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)
    d.procs.append(p)
    for m in msgs:
        p.stdin.write(json.dumps(m) + "\n"); p.stdin.flush()
        while "id" in m:
            line = p.stdout.readline()
            check(line, f"server exited before answering request {m['id']}")
            if json.loads(line).get("id") == m["id"]:
                break
    p.stdin.close()
    check(p.wait(timeout=20) == 0, f"server exited {p.returncode}")
    text = trace.read_text(errors="replace")
    check("execve(" in text, "trace captured nothing, so this proves nothing")
    inet = [line for line in text.splitlines() if re.search(r"AF_INET6?\b", line)]
    check(not inet, "IP sockets used:\n" + "\n".join(inet[:5]))
    files = sorted(str(f.relative_to(home)) for f in home.rglob("*") if f.is_file())
    check(files == [".snap/snap.log"], f"files written: {files[:5]}")


# ----- Wayland -----

def wayland_annotate(d, expect_log):
    p = d.start()
    check(expect_log in d.log(), f"log lacks {expect_log!r}:\n{d.log()}")
    d.key("n"); d.click(300, 500); d.key("Return")
    data, img, png, j = d.saved()
    d.exited(p)
    check(data["source"]["session_type"] == "wayland", "session type")
    check(data["source"]["window_title"] is None, "window title on Wayland")
    check(img.size == (W, H), f"image {img.size}")
    check(near(data["annotations"][0]["position"], (300, 500)), f"{data['annotations']}")
    check(not list(d.snap.glob("captures/*")), "raw capture left behind")
    return img


@test(lambda: Wayland("ok"))
def wl_portal_capture(d):
    img = wayland_annotate(d, "screen captured via portal")
    check(img.getpixel((900, 700)) == (10, 120, 30), "not the portal's image")
    check(not list(d.run.glob("*.portal.png")), "portal file was not moved out")


@test(lambda: Wayland("deny"))
def wl_portal_denied_falls_back_to_grim(d):
    wayland_annotate(d, "screen captured via grim")


@test(lambda: Wayland("foreign"))
def wl_portal_non_file_uri_is_rejected(d):
    wayland_annotate(d, "not a local file")


@test(lambda: Wayland())
def wl_no_portal_uses_grim(d):
    wayland_annotate(d, "screen captured via grim")


@test(lambda: Wayland("ok"))
def wl_region_and_text_label(d):
    p = d.start()
    d.drag(200, 300, 800, 700)
    d.key("t"); d.click(400, 500); d.type("fix this"); d.key("Return"); d.key("Return")
    data, img, png, j = d.saved()
    d.exited(p)
    check(near(img.size, (600, 400)), f"image {img.size}")
    check([x.get("content") for x in data["annotations"]] == ["fix this"], f"{data['annotations']}")


@test(X11)
def sec_tray_start_keeps_snap_dir_and_log_private(d):
    p = d.spawn([SNAP])
    wait_for("tray ready", lambda: "snap ready" in d.log() or d._died(p))
    check(mode(d.snap) == 0o700, f"~/.snap is {oct(mode(d.snap))}")
    check(mode(d.snap / "snap.log") == 0o600, f"snap.log is {oct(mode(d.snap / 'snap.log'))}")


@test(lambda: Wayland("ok"))
def wl_escape_discards(d):
    p = d.start()
    d.key("Escape")
    d.exited(p)
    check(not list(d.snap.glob("inbox/*")) and not list(d.snap.glob("captures/*")), "files left")


def run_one(name, factory, fn):
    """Run one test on a fresh desktop. True if it passed."""
    started, d = time.time(), None
    try:
        d = factory()
        fn(d)
        print(f"ok    {name} ({time.time() - started:.1f}s)", flush=True)
        return True
    except Exception as e:
        print(f"FAIL  {name}: {e or type(e).__name__}", flush=True)
        if not isinstance(e, AssertionError):
            traceback.print_exc()
        if d:
            print("      " + "\n      ".join(d.log().splitlines()[-14:]))
            for f in sorted(d.run.glob("*.log")):
                tail = f.read_text(errors="replace").strip().splitlines()[-4:]
                if tail:
                    print(f"      [{f.name}] " + " | ".join(tail)[:500])
            sys.stdout.flush()
        return False
    finally:
        if d:
            d.close()


def main():
    args = sys.argv[1:]
    repeat = 1
    if args[:1] == ["--repeat"]:
        check(len(args) > 1 and args[1].isdigit() and int(args[1]) > 0, "--repeat needs a count")
        repeat, args = int(args[1]), args[2:]
    OUT.mkdir(parents=True, exist_ok=True)
    chosen = [t for t in TESTS if not args or any(o in t[0] for o in args)]
    check(chosen, f"no test matches {args}")
    # With --repeat, every round runs every chosen test, and all failures are
    # counted: this is how to measure a failure that only happens sometimes.
    runs = failed = 0
    failures = {}
    for _ in range(repeat):
        for name, factory, fn in chosen:
            runs += 1
            if not run_one(name, factory, fn):
                failed += 1
                failures[name] = failures.get(name, 0) + 1
    print(f"\n{runs - failed}/{runs} passed")
    for name, n in sorted(failures.items()):
        print(f"  {name}: failed {n} of {repeat}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
