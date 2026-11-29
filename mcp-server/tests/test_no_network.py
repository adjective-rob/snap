"""The privacy claim for the MCP server: a real stdio session resolves no
hostnames, opens no IP sockets, and writes nothing outside ~/.snap.

The server runs as a subprocess, started the way MCP clients start it, with a
Python audit hook recording every socket call. FastMCP once checked PyPI for
updates at startup; this is the test that would have caught it."""

import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

SERVER = Path(__file__).resolve().parent.parent / "server.py"

# Runs `target` as __main__ with socket use recorded to `log`, one JSON list
# per line. AF_UNIX is not recorded: asyncio uses it internally.
WRAPPER = r"""
import json, runpy, socket, sys
log, target = sys.argv[1], sys.argv[2]
def hook(event, args):
    if event in ("socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr"):
        detail = repr(args[0])
    elif event in ("socket.connect", "socket.bind", "socket.sendto"):
        if getattr(args[0], "family", None) == getattr(socket, "AF_UNIX", object()):
            return
        detail = repr(args[1])
    else:
        return
    with open(log, "a") as f:
        f.write(json.dumps([event, detail]) + "\n")
sys.addaudithook(hook)
sys.argv = [target]
runpy.run_path(target, run_name="__main__")
"""


def run_traced(target, home, messages=()):
    """Run `target`, send each JSON-RPC message and wait for the reply to
    those that have an id. Returns (replies by id, stderr, socket events)."""
    log = Path(home) / "socket-events"
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home))
    # Even a user who asked FastMCP for update checks gets none from Snap.
    env["FASTMCP_CHECK_FOR_UPDATES"] = "stable"
    env["FASTMCP_SHOW_SERVER_BANNER"] = "true"
    for name in ("XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME"):
        env.pop(name, None)
    with tempfile.TemporaryFile("w+") as stderr:
        proc = subprocess.Popen(
            [sys.executable, "-c", WRAPPER, str(log), str(target)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr,
            text=True, env=env, cwd=home,
        )
        watchdog = threading.Timer(60, proc.kill)
        watchdog.start()
        replies = {}
        try:
            for message in messages:
                proc.stdin.write(json.dumps(message) + "\n")
                proc.stdin.flush()
                while "id" in message and message["id"] not in replies:
                    line = proc.stdout.readline()
                    if not line:
                        break
                    reply = json.loads(line)  # stdout carries nothing but JSON-RPC
                    if "id" in reply:
                        replies[reply["id"]] = reply
            proc.stdin.close()
            proc.wait()
        finally:
            watchdog.cancel()
            proc.stdout.close()
        stderr.seek(0)
        err = stderr.read()
    events = []
    if log.exists():
        events = [json.loads(line) for line in log.read_text().splitlines()]
        log.unlink()
    return replies, err, events


def network_events(events):
    """Drop what is not network use: on Windows asyncio builds its internal
    wake-up socket pair over loopback."""
    if sys.platform != "win32":
        return events
    return [e for e in events
            if not (e[0] in ("socket.connect", "socket.bind") and "127.0.0.1" in e[1])]


class NoNetworkTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)

    def test_stdio_session_uses_no_network_and_stays_in_dot_snap(self):
        messages = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
                "protocolVersion": "2025-06-18", "capabilities": {},
                "clientInfo": {"name": "test", "version": "0"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
             "params": {"name": "check_new_annotations", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "get_latest_annotation", "arguments": {}}},
        ]
        replies, err, events = run_traced(SERVER, self.home, messages)

        self.assertEqual(sorted(replies), [1, 2, 3], err[-800:])
        self.assertEqual(replies[1]["result"]["serverInfo"]["name"], "snap-mcp")
        self.assertNotIn("error", replies[2])

        self.assertEqual(network_events(events), [])

        outside = sorted(
            str(p.relative_to(self.home)) for p in self.home.rglob("*")
            if p.is_file() and ".snap" not in p.relative_to(self.home).parts[:1])
        self.assertEqual(outside, [], "the server wrote outside ~/.snap")
        self.assertTrue((self.home / ".snap" / "snap.log").exists())

    def test_the_trace_sees_network_use(self):
        """Control: without this, an empty trace would prove nothing."""
        script = self.home / "lookup.py"
        script.write_text(
            "import socket\n"
            "try:\n    socket.getaddrinfo('pypi.org', 443)\nexcept OSError:\n    pass\n"
            "s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)\n"
            "try:\n    s.connect(('192.0.2.1', 9))\nexcept OSError:\n    pass\n"
        )
        _, _, events = run_traced(script, self.home)
        self.assertEqual([e[0] for e in events], ["socket.getaddrinfo", "socket.connect"])


if __name__ == "__main__":
    unittest.main()
