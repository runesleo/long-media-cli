"""Smoke checks for packaging and CLI entry points (no transcription)."""

from __future__ import annotations

import importlib
import subprocess
import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
MODULES = (
    "ingest",
    "transcribe_chunked",
    "digest",
    "download_twitter_space",
)


class PackagingLayoutTests(unittest.TestCase):
    def test_pyproject_declares_entry_points(self) -> None:
        text = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn("[project.scripts]", text)
        self.assertIn('long-media-cli = "ingest:main"', text)
        self.assertIn('long-media = "ingest:main"', text)
        self.assertIn("py-modules", text)
        for name in MODULES:
            self.assertIn(f'"{name}"', text)

    def test_sibling_modules_stay_beside_ingest(self) -> None:
        """ingest subprocesses siblings via Path(__file__).parent — keep flat layout."""
        ingest = importlib.import_module("ingest")
        root = Path(ingest.__file__).resolve().parent
        for name in ("transcribe_chunked.py", "digest.py", "download_twitter_space.py"):
            self.assertTrue((root / name).is_file(), f"missing sibling {name} under {root}")

    def test_cli_mains_are_callable(self) -> None:
        for name in MODULES:
            mod = importlib.import_module(name)
            self.assertTrue(callable(getattr(mod, "main", None)), f"{name}.main missing")


class CliHelpSmokeTests(unittest.TestCase):
    def test_ingest_help_exits_zero(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "ingest.py"), "--help"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Unified long video + podcast ingest", proc.stdout)

    def test_console_script_help_when_installed(self) -> None:
        """Skip if package is not installed; pass after `pip install -e .`."""
        from importlib.metadata import PackageNotFoundError, distribution
        from shutil import which

        exe = which("long-media-cli")
        if exe is None:
            local = Path.home() / ".local" / "bin" / "long-media-cli"
            exe = str(local) if local.is_file() else None
        if exe is None:
            try:
                distribution("long-media-cli")
            except PackageNotFoundError:
                self.skipTest("long-media-cli not installed (pip install -e .)")
            proc = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "import sys; from ingest import main; sys.argv=['long-media-cli','--help']; main()",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
        else:
            proc = subprocess.run(
                [exe, "--help"],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Unified long video + podcast ingest", proc.stdout)



if __name__ == "__main__":
    unittest.main()
