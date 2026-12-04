---
name: longcut
description: Turn a long talking-head video into short summary clips (reels, shorts, TikToks) with burned-in captions, using the longcut CLI. Use when the user asks to summarize, cut down, make reels/shorts from, or remove silences from a video file.
---

# longcut: summary clips from long videos

You edit by choosing **which transcript segments to keep and in which order**. The
`longcut` CLI does the media work (transcription, cutting, captions, rendering). You never
invent words: every second of the output is something the speaker actually said.

## 1. Transcribe

```bash
longcut transcribe "<video>" --lang es        # local, nothing leaves the machine
longcut transcribe "<video>" --engine groq    # faster, uploads audio (needs GROQ_API_KEY)
```

This creates `<video>.longcut/` with `transcript.txt` (numbered segments with timestamps)
and `transcript.json` (word-level timings). Read `transcript.txt` in full before choosing.

If the user only wants dead air and filler words removed (no summary), run
`longcut tighten "<video>"`, then render `cuts.tight.json` and stop here.

## 2. Choose the segments (the editorial method)

Ask for or assume: target length (default 45-75 s), number of clips (default 1),
format (default 9x16), caption language = spoken language.

Build each clip with this structure:

1. **Hook (first 2-5 s).** The single most surprising, specific, or emotional line in the
   video, even if it was said near the end. A number, a strong claim, a question, or a
   mistake people make. Never open with greetings, names, or "today I'm going to talk about".
2. **Context (one segment).** Just enough for the hook to make sense.
3. **Core (2-4 points).** The most useful ideas, each a complete thought. Prefer concrete
   examples over general statements. Drop repetitions, tangents, and false starts.
4. **Close.** A sentence that lands: a conclusion, a takeaway, or the speaker's own call to
   action. Never end mid-idea.

Rules:
- Use whole segments. If a segment starts or ends badly, use `{"start": s, "end": e}` with
  times taken from the word timings in `transcript.json`.
- Every clip must make sense to someone who never saw the original. Cut lines that refer
  to things outside the clip ("as I said before", "like in the last video", "this here").
- Keep the speaker's meaning. Don't stitch fragments into a claim they didn't make.
- For several clips, give each a different hook and topic; don't repeat segments across clips.
- Set `"tighten": true` to also remove long pauses and filler words inside the kept segments.

## 3. Write cuts.json and check it

Save in the working folder, e.g. `<video>.longcut/cuts.json`:

```json
{
  "clips": [
    {
      "name": "summary-60s",
      "target_seconds": 60,
      "tighten": true,
      "segments": [
        {"id": 37},
        {"ids": [4, 6]},
        {"ids": [12, 14]},
        {"ids": [21, 22]},
        {"id": 40}
      ]
    }
  ]
}
```

Then verify. This prints each clip's length and the exact text it will contain:

```bash
longcut check "<video>" --cuts "<video>.longcut/cuts.json"
```

Read the text out loud in your head. If it doesn't flow, or it is more than 15% off the
target length, adjust and check again. Show the user the clip text and length before
rendering if they asked to review first.

## 4. Render

```bash
longcut render "<video>" --cuts "<video>.longcut/cuts.json" --format 9x16
```

Useful options: `--captions srt|none` (no burned captions), `--uppercase`, `--font "Name"
--fonts-dir ./fonts`, `--highlight FFE14D`, `--hw` (fast hardware encoding on Macs),
`--only <clip-name>`.

Outputs go to `<video>.longcut/out/`: `<clip>.mp4`, `<clip>.srt`, and `<clip>.ranges.txt`
(source timestamps, handy for rebuilding the edit in Premiere, CapCut, or DaVinci).

## 5. Report

Tell the user, per clip: file path, final length, the hook line you chose, and one line on
what was left out and why. Mention anything uncertain (e.g. words the transcript may have
misheard in the captions) so they can fix it before publishing.
