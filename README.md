# longcut

**Turn long talking-head videos into short, subtitled summary clips — edited by Claude Code.**

[Español](README.es.md)

You record 10, 20, 40 minutes of someone talking. You need a 60-second reel with a strong
hook, no dead air, and captions. `longcut` splits that job in two:

- **The editorial decision** — which lines to keep and in what order — is made by an AI
  agent (Claude Code) reading a numbered, timestamped transcript. Or by you, by hand.
- **The media work** — transcription, frame-accurate cuts, vertical reframing, burned-in
  word-by-word captions, loudness normalization — is done by a small, scriptable CLI on top
  of ffmpeg.

The output is only ever made of things the speaker actually said. Nothing is generated.

```
long video ──► transcribe ──► transcript.txt ──► (Claude Code picks segments) ──► cuts.json
                                                                                     │
          summary-60s.mp4 + .srt + .ranges.txt ◄── render ◄── check ◄─────────────────┘
```

## Features

- **Word-level transcription**, locally with [faster-whisper](https://github.com/SYSTRAN/faster-whisper)
  (nothing leaves your machine) or through Groq's hosted Whisper (fast).
- **Simple cut lists** (`cuts.json`) that reference transcript segment numbers, so an
  LLM can edit reliably without guessing timestamps. Segments play in the order you list
  them — open with the best line even if it was said last.
- **Tighten mode**: drops long pauses and filler words (eh, um, mmm…) inside kept segments,
  or across the whole video.
- **Reframe** to 9:16, 4:5, 1:1, 16:9 or keep the original.
- **Captions** in the short-form style: 2–4 words at a time, current word highlighted,
  custom font and color, uppercase option. Also exports a clean `.srt`.
- **Hand-off friendly**: every clip ships with a `.ranges.txt` of source timestamps so an
  editor can rebuild or polish it in Premiere, DaVinci Resolve or CapCut.
- **Claude Code skill** included with a step-by-step editorial method (hook → context →
  key points → close).
- Spanish and English first-class; any language Whisper supports works.

## Install

Requirements: Python 3.9+ and [ffmpeg](https://ffmpeg.org/download.html).

```bash
# macOS
brew install ffmpeg
# Windows
winget install ffmpeg
# Debian/Ubuntu
sudo apt install ffmpeg
```

```bash
pip install "git+https://github.com/Pdrojp/longcut.git#egg=longcut[local]"
```

Drop `[local]` if you will only use the Groq engine.

## Quick start

```bash
# 1. Transcribe (creates talk.longcut/ next to the video)
longcut transcribe talk.mp4 --lang en

# 2a. Just remove dead air and fillers…
longcut tighten talk.mp4
longcut render talk.mp4 --cuts talk.longcut/cuts.tight.json --format 16x9

# 2b. …or write a summary cut list (by hand or with Claude Code)
cp examples/cuts.example.json talk.longcut/cuts.json   # then edit the segment ids
longcut check  talk.mp4 --cuts talk.longcut/cuts.json  # length + exact text of each clip
longcut render talk.mp4 --cuts talk.longcut/cuts.json --format 9x16
```

Results land in `talk.longcut/out/`.

## Using it with Claude Code

Install the skill once:

```bash
longcut install-skill --user      # available in every project
# or: longcut install-skill       # only in the current folder
```

Then ask Claude Code something like:

> Make a 60-second vertical summary of `interview.mp4` with captions, and a 30-second clip
> about the pricing question.

Claude transcribes, reads the transcript, chooses and orders the segments, checks the
resulting text and length with `longcut check`, renders, and reports which hook it picked.
The method it follows is in [`src/longcut/skill/SKILL.md`](src/longcut/skill/SKILL.md).

## cuts.json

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
        {"start": 301.4, "end": 306.9}
      ]
    }
  ]
}
```

| Field | Meaning |
|---|---|
| `id` / `ids` | One transcript segment, or an inclusive range `[first, last]` |
| `start` / `end` | Raw seconds in the source, for finer trims |
| `tighten` | Remove pauses longer than `max_gap` (default 0.6 s) and filler words |
| `target_seconds` | Optional; `longcut check` reports how far off the clip is |

## Render options

| Option | Default | |
|---|---|---|
| `--format` | `9x16` | `original`, `9x16`, `4x5`, `1x1`, `16x9` |
| `--captions` | `burn` | `burn`, `srt` (file only), `none` |
| `--font`, `--fonts-dir` | Arial | Caption font family and a folder with its .ttf/.otf |
| `--uppercase` | off | Captions in capital letters |
| `--highlight` | `FFE14D` | Color of the word being spoken (`--no-karaoke` to disable) |
| `--words` | 3 | Max words on screen |
| `--hw` | off | Apple VideoToolbox hardware encoding (much faster on Macs) |
| `--no-loudnorm` | off | Skip loudness normalization (-14 LUFS by default) |
| `--only` | | Render only some clips by name |

## Privacy

- `--engine local` keeps audio and transcripts on your machine.
- `--engine groq` uploads a compressed mono audio track to Groq. Don't use it for
  recordings you're not allowed to share with a third party.
- Your media, transcripts and outputs live in `<video>.longcut/` next to the video and are
  git-ignored by default. Never commit client footage to a fork.

## Roadmap

- FCPXML / EDL export to open the cut directly in Premiere, Resolve and Final Cut
- Automatic speaker-centered reframing (face tracking) for 9:16
- Long-audio chunking for the Groq engine (>25 MB)
- B-roll and on-screen title cards from `cuts.json`

## Contributing

Issues and pull requests are welcome, in English or Spanish. See
[CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
