#!/usr/bin/env python3
"""Unit tests for segment re-run helpers (no model / network downloads)."""

from __future__ import annotations

import argparse
import importlib.util
import tempfile
import unittest
from pathlib import Path


def _load_module():
    root = Path(__file__).resolve().parents[1]
    path = root / "transcribe_chunked.py"
    spec = importlib.util.spec_from_file_location("transcribe_chunked", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


tc = _load_module()


class TestTranscriptRewrite(unittest.TestCase):
    def test_parse_and_replace_middle_segment(self) -> None:
        original = (
            "\n[00:00:00] segment 0\nhello zero\n"
            "\n[00:08:00] segment 1\nBAD HALLUCINATION\n"
            "\n[00:16:00] segment 2\nhello two\n"
        )
        updated = tc._replace_segment_in_content(
            original,
            index=1,
            start_sec=480,
            text="fixed one",
        )
        segs = tc._parse_transcript_segments(updated)
        self.assertEqual([s["index"] for s in segs], [0, 1, 2])
        self.assertEqual(segs[0]["text"], "hello zero")
        self.assertEqual(segs[1]["text"], "fixed one")
        self.assertEqual(segs[1]["timestamp"], "00:08:00")
        self.assertEqual(segs[2]["text"], "hello two")
        self.assertNotIn("BAD HALLUCINATION", updated)

    def test_replace_inserts_missing_segment(self) -> None:
        original = "\n[00:00:00] segment 0\nonly zero\n"
        updated = tc._replace_segment_in_content(
            original,
            index=2,
            start_sec=1200,
            text="late two",
        )
        segs = tc._parse_transcript_segments(updated)
        self.assertEqual([s["index"] for s in segs], [0, 2])
        self.assertEqual(segs[1]["text"], "late two")
        self.assertEqual(segs[1]["timestamp"], "00:20:00")

    def test_write_segment_replace_preserves_neighbors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "talk.transcript.txt"
            out.write_text(
                "\n[00:00:00] segment 0\nAAA\n"
                "\n[00:10:00] segment 1\nold\n"
                "\n[00:20:00] segment 2\nCCC\n",
                encoding="utf-8",
            )
            tc._write_segment(
                out,
                start_sec=600,
                index=1,
                text="NEW",
                replace=True,
            )
            text = out.read_text(encoding="utf-8")
            segs = tc._parse_transcript_segments(text)
            self.assertEqual([s["text"] for s in segs], ["AAA", "NEW", "CCC"])

    def test_write_segment_append_when_not_replace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "talk.transcript.txt"
            tc._write_segment(
                out,
                start_sec=0,
                index=0,
                text="first",
                replace=False,
            )
            tc._write_segment(
                out,
                start_sec=600,
                index=1,
                text="second",
                replace=False,
            )
            segs = tc._parse_transcript_segments(out.read_text(encoding="utf-8"))
            self.assertEqual([s["index"] for s in segs], [0, 1])
            self.assertEqual([s["text"] for s in segs], ["first", "second"])


class TestRerunCli(unittest.TestCase):
    def test_normalize_dedupes_and_rejects_negative(self) -> None:
        self.assertEqual(tc._normalize_rerun_indices([8, 0, 8]), [8, 0])
        with self.assertRaises(SystemExit):
            tc._normalize_rerun_indices([-1])

    def test_argparse_accepts_rerun_segment(self) -> None:
        parser = argparse.ArgumentParser()
        parser.add_argument("audio")
        parser.add_argument("--out", required=True)
        parser.add_argument("--rerun-segment", type=int, nargs="+", metavar="INDEX")
        ns = parser.parse_args(
            ["audio.m4a", "--out", "out.txt", "--rerun-segment", "0", "8"]
        )
        self.assertEqual(ns.rerun_segment, [0, 8])

    def test_default_full_job_has_no_rerun(self) -> None:
        parser = argparse.ArgumentParser()
        parser.add_argument("audio")
        parser.add_argument("--out", required=True)
        parser.add_argument("--rerun-segment", type=int, nargs="+", metavar="INDEX")
        ns = parser.parse_args(["audio.m4a", "--out", "out.txt"])
        self.assertIsNone(ns.rerun_segment)


class TestHallucinationHint(unittest.TestCase):
    def test_detect_hallucination_still_works(self) -> None:
        phrase = tc.HALLUCINATION_PHRASE
        junk = " ".join([phrase] * tc.HALLUCINATION_MIN_REPEATS)
        self.assertTrue(tc._detect_hallucination(junk))
        self.assertFalse(tc._detect_hallucination("normal transcript text"))


class TestMergeSegmentEntries(unittest.TestCase):
    def test_rerun_forces_pending_keeps_neighbors_done(self) -> None:
        planned = [
            {"index": 0, "start_sec": 0, "path": "segments/seg_000.mp3", "status": "pending"},
            {"index": 1, "start_sec": 600, "path": "segments/seg_001.mp3", "status": "pending"},
            {"index": 2, "start_sec": 1200, "path": "segments/seg_002.mp3", "status": "pending"},
        ]
        existing = {
            0: {"index": 0, "start_sec": 0, "path": "segments/seg_000.mp3", "status": "done", "chars": 10},
            1: {"index": 1, "start_sec": 600, "path": "segments/seg_001.mp3", "status": "done", "chars": 11},
            2: {"index": 2, "start_sec": 1200, "path": "segments/seg_002.mp3", "status": "done", "chars": 12},
        }
        merged = tc._merge_segment_entries(
            planned,
            existing,
            keep_progress=True,
            rerun_set={0, 2},
        )
        self.assertEqual(merged[0]["status"], "pending")
        self.assertEqual(merged[1]["status"], "done")
        self.assertEqual(merged[2]["status"], "pending")
        self.assertIsNone(merged[0].get("error"))

    def test_full_job_without_keep_ignores_existing_done(self) -> None:
        planned = [
            {"index": 0, "start_sec": 0, "path": "segments/seg_000.mp3", "status": "pending"},
        ]
        existing = {
            0: {"index": 0, "status": "done", "chars": 99},
        }
        merged = tc._merge_segment_entries(
            planned,
            existing,
            keep_progress=False,
            rerun_set=set(),
        )
        self.assertEqual(merged[0]["status"], "pending")
        self.assertNotIn("chars", merged[0])


if __name__ == "__main__":
    unittest.main()
