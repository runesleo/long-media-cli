# Chunked local transcription

Use `transcribe_chunked.py` when **any** of:

- Duration **> 20 minutes**
- File size **> 25 MB**
- Source is podcast / 小宇宙 / Twitter(X) Space replay
- Whole-file whisper produced **0-byte** output or hung

Do **not** run whole-file whisper on 90+ minute audio.

## Command

```bash
python3 transcribe_chunked.py SOURCE_AUDIO \
  --out OUTPUT.txt \
  --language zh \
  --engine auto \
  --resume
```

## Key flags

| Flag | Default | Notes |
|------|---------|-------|
| `--segment-sec` | 600 | Spaces often **480** (8 min) |
| `--engine` | auto | `auto` (prefer mlx, else faster-whisper) \| `mlx` \| `faster` \| `openai` — auto never picks openai |
| `--resume` | off | Skip `done` segments in manifest |
| `--rerun-segment` | off | Re-transcribe only listed indices (e.g. `0 8`); replaces those blocks in `--out` |
| `--dry-run` | off | ffmpeg split + manifest only |

## Output layout

```text
OUTPUT.txt                    # master transcript (incremental append)
OUTPUT.txt.chunks/manifest.json
OUTPUT.txt.chunks/segments/seg_NNN.mp3
```

Transcript block format:

```text
[00:00:00] segment 0
<text>

[00:10:00] segment 1
<text>
```

## Resume

```bash
python3 transcribe_chunked.py SOURCE --out SAME.txt --resume --engine mlx
```

Monitor progress: `tail -f SAME.txt`

## Re-run one segment (hallucination fix)

When mlx repeats lyrics-like garbage on intro/outro (`seg_0` / last segment), redo only those indices — other segments stay as-is and their transcript blocks are preserved:

```bash
python3 transcribe_chunked.py SOURCE --out SAME.txt --engine mlx \
  --rerun-segment 0 8
```

`--rerun-segment` keeps the existing job (like `--resume` for neighbors), forces the listed indices back to `pending`, re-transcribes them, and **replaces** their `[HH:MM:SS] segment N` blocks in `SAME.txt`. Do not combine with `--rebuild-out`. When `--rerun-segment` is set, `--max-segments` is ignored (only the listed indices run).
