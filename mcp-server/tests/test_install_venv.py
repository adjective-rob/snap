"""install.sh rebuilds the MCP server's virtualenv instead of upgrading it in
place, and puts the old one back if the build fails. The real build needs the
network, so these tests swap in a fake one."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "install.sh"

GOOD_BUILD = "build_venv() { mkdir .venv && touch .venv/new; }"
FAILING_BUILD = "build_venv() { mkdir .venv && touch .venv/partial && return 1; }"


@unittest.skipIf(sys.platform == "win32", "install.sh is for Linux and macOS")
class RebuildVenvTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "mcp server"  # a space: paths must be quoted
        self.venv = self.dir / ".venv"
        self.old = self.dir / ".venv.old"
        self.venv.mkdir(parents=True)
        (self.venv / "stale-package").write_text("")

    def rebuild(self, build):
        # Sourcing must only define functions: with a fake HOME and no network
        # tools on PATH, an install that started anyway would fail loudly.
        return subprocess.run(
            ["bash", "-c", f'. "$1"; {build}; rebuild_venv "$2"', "-", str(SCRIPT), str(self.dir)],
            capture_output=True, text=True, timeout=30,
            env={"PATH": "/usr/bin:/bin", "HOME": str(self.dir)})

    def names(self):
        return sorted(p.name for p in self.venv.iterdir())

    def test_sourcing_does_not_start_an_install(self):
        out = subprocess.run(["bash", "-c", '. "$1"; echo sourced', "-", str(SCRIPT)],
                             capture_output=True, text=True, timeout=30,
                             env={"PATH": "/usr/bin:/bin", "HOME": str(self.dir)})
        self.assertEqual((out.returncode, out.stdout, out.stderr), (0, "sourced\n", ""))

    def test_rebuild_drops_what_the_old_venv_held(self):
        out = self.rebuild(GOOD_BUILD)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(self.names(), ["new"])
        self.assertFalse(self.old.exists())

    def test_first_install_has_no_venv_to_move(self):
        (self.venv / "stale-package").unlink()
        self.venv.rmdir()
        out = self.rebuild(GOOD_BUILD)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(self.names(), ["new"])

    def test_failed_build_puts_the_old_venv_back(self):
        out = self.rebuild(FAILING_BUILD)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("previous install was left as it was", out.stderr)
        self.assertEqual(self.names(), ["stale-package"])
        self.assertFalse(self.old.exists())

    def test_killed_build_is_recovered_on_the_next_run(self):
        # State after a kill -9 mid-build: the good venv aside, a partial one in place.
        self.venv.rename(self.old)
        self.venv.mkdir()
        (self.venv / "partial").write_text("")
        out = self.rebuild(FAILING_BUILD)
        self.assertNotEqual(out.returncode, 0)
        self.assertEqual(self.names(), ["stale-package"])
        out = self.rebuild(GOOD_BUILD)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(self.names(), ["new"])
        self.assertFalse(self.old.exists())

    def test_interrupted_build_puts_the_old_venv_back(self):
        out = self.rebuild("build_venv() { mkdir .venv; kill -INT $BASHPID; sleep 5; }")
        self.assertNotEqual(out.returncode, 0)
        self.assertEqual(self.names(), ["stale-package"])
        self.assertFalse(self.old.exists())


if __name__ == "__main__":
    unittest.main()
