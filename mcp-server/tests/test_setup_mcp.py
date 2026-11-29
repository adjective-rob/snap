"""setup-mcp.sh must treat client configs as data. Runs in a fake HOME."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "setup-mcp.sh"


@unittest.skipIf(sys.platform == "win32", "setup-mcp.sh is for Linux and macOS")
class SetupMcpTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # A directory name with a quote: it ends up in the registered paths.
        self.repo = Path(tmp.name) / "o'brien snap"
        self.home = Path(tmp.name) / "home"
        venv = self.repo / "mcp-server" / ".venv" / "bin"
        venv.mkdir(parents=True)
        shutil.copy(SCRIPT, self.repo)
        (self.repo / "mcp-server" / "server.py").write_text("")
        # Stands in for the venv's Python; the import check always passes.
        self.python = venv / "python"
        self.python.write_text(
            f'#!/bin/bash\n[ "$2" = "from server import mcp" ] && exit 0\nexec "{sys.executable}" "$@"\n')
        self.python.chmod(0o755)
        self.config = self.home / ".cursor" / "mcp.json"
        self.config.parent.mkdir(parents=True)

    def run_script(self):
        # A bare PATH, so a real `claude` CLI is never reconfigured.
        return subprocess.run(["/bin/bash", str(self.repo / "setup-mcp.sh")], text=True, capture_output=True,
                              env={"HOME": str(self.home), "PATH": "/usr/bin:/bin"})

    def assert_registered(self):
        data = json.loads(self.config.read_text())
        self.assertEqual(data["mcpServers"]["snap"],
                         {"command": str(self.python), "args": [str(self.repo / "mcp-server" / "server.py")]})
        return data

    def test_creates_missing_config(self):
        self.assertEqual(self.run_script().returncode, 0)
        self.assert_registered()

    def test_escapes_and_other_servers_survive(self):
        other = {"command": "C:\\tools\\new", "env": {"A": 'say "hi"\nünï'}}
        self.config.write_text(json.dumps({"theme": "x", "mcpServers": {"other": other}}))
        self.assertEqual(self.run_script().returncode, 0)
        data = self.assert_registered()
        self.assertEqual(data["mcpServers"]["other"], other)
        self.assertEqual(data["theme"], "x")

    def test_config_content_is_never_executed(self):
        marker = self.home / "executed"
        value = f"''' + (__import__('os').system('touch {marker}') and '' or '') + '''"
        self.config.write_text(json.dumps({"a": value}))
        self.assertEqual(self.run_script().returncode, 0)
        self.assertFalse(marker.exists())
        self.assertEqual(self.assert_registered()["a"], value)

    def test_bad_config_is_left_unchanged(self):
        for bad in ("{not json", "[]", '{"mcpServers": []}'):
            with self.subTest(bad):
                self.config.write_text(bad)
                self.assertNotEqual(self.run_script().returncode, 0)
                self.assertEqual(self.config.read_text(), bad)
                self.assertEqual(os.listdir(self.config.parent), ["mcp.json"])

    def test_symlink_and_mode_are_kept(self):
        real = self.home / "dotfiles.json"
        real.write_text("{}")
        real.chmod(0o640)
        self.config.symlink_to(real)
        self.assertEqual(self.run_script().returncode, 0)
        self.assertTrue(self.config.is_symlink())
        self.assertEqual(real.stat().st_mode & 0o777, 0o640)
        self.assert_registered()


if __name__ == "__main__":
    unittest.main()
