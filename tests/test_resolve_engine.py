#!/usr/bin/env python3
"""Unit tests for --engine auto-detect (no model downloads)."""

from __future__ import annotations

import importlib
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

tc = importlib.import_module("transcribe_chunked")


class ResolveEngineTests(unittest.TestCase):
    def test_auto_prefers_mlx_when_available(self) -> None:
        with (
            patch.object(tc, "_mlx_available", return_value=True),
            patch.object(tc, "_faster_available", return_value=True) as faster,
        ):
            self.assertEqual(tc.resolve_engine("auto"), "mlx")
            faster.assert_not_called()

    def test_auto_falls_back_to_faster_when_mlx_missing(self) -> None:
        with (
            patch.object(tc, "_mlx_available", return_value=False),
            patch.object(tc, "_faster_available", return_value=True),
            patch.object(tc, "_log") as log,
        ):
            self.assertEqual(tc.resolve_engine("auto"), "faster")
            log.assert_called()
            self.assertIn("faster-whisper", log.call_args[0][0])

    def test_auto_never_selects_openai(self) -> None:
        with (
            patch.object(tc, "_mlx_available", return_value=False),
            patch.object(tc, "_faster_available", return_value=False),
        ):
            with self.assertRaises(SystemExit) as ctx:
                tc.resolve_engine("auto")
            self.assertEqual(ctx.exception.code, 1)

    def test_auto_error_mentions_explicit_openai(self) -> None:
        with (
            patch.object(tc, "_mlx_available", return_value=False),
            patch.object(tc, "_faster_available", return_value=False),
            patch.object(tc, "_die", side_effect=SystemExit(1)) as die,
        ):
            with self.assertRaises(SystemExit):
                tc.resolve_engine("auto")
            msg = die.call_args[0][0]
            self.assertIn("--engine openai", msg)
            self.assertNotIn("using openai", msg.lower())

    def test_explicit_mlx_fails_when_unavailable(self) -> None:
        with patch.object(tc, "_mlx_available", return_value=False):
            with self.assertRaises(SystemExit):
                tc.resolve_engine("mlx")

    def test_explicit_faster_fails_when_unavailable(self) -> None:
        with patch.object(tc, "_faster_available", return_value=False):
            with self.assertRaises(SystemExit):
                tc.resolve_engine("faster")

    def test_explicit_openai_unchanged(self) -> None:
        with (
            patch.object(tc, "_mlx_available", return_value=False),
            patch.object(tc, "_faster_available", return_value=False),
        ):
            self.assertEqual(tc.resolve_engine("openai"), "openai")

    def test_dry_run_soft_resolve_without_engines(self) -> None:
        with (
            patch.object(tc, "_mlx_available", return_value=False),
            patch.object(tc, "_faster_available", return_value=False),
        ):
            self.assertEqual(tc.resolve_engine("auto", require=False), "mlx")

    def test_cli_default_is_auto(self) -> None:
        self.assertEqual(tc.DEFAULT_ENGINE, "auto")
        self.assertIn("auto", tc.ENGINES)


class AvailabilityHelpersTests(unittest.TestCase):
    def test_mlx_available_uses_which(self) -> None:
        with patch.object(tc, "_which", return_value="/usr/bin/mlx_whisper"):
            self.assertTrue(tc._mlx_available())
        with patch.object(tc, "_which", return_value=None):
            self.assertFalse(tc._mlx_available())

    def test_faster_available_import_only(self) -> None:
        import types

        stub = types.ModuleType("faster_whisper")
        with patch.dict(sys.modules, {"faster_whisper": stub}):
            self.assertTrue(tc._faster_available())
        with patch.dict(sys.modules, {"faster_whisper": None}):
            self.assertFalse(tc._faster_available())


if __name__ == "__main__":
    unittest.main()
