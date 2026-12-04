"""Command-line interface: longcut <command> ..."""

from __future__ import annotations

import argparse
import json
import sys
from importlib import resources
from pathlib import Path

from . import __version__, cuts, media, subtitles, transcribe
from .render import FORMATS, RenderOptions, render_clip


def workdir_for(video: Path, override: str | None) -> Path:
    return Path(override) if override else video.with_name(video.stem + ".longcut")


def cmd_transcribe(a) -> int:
    video = Path(a.video)
    wd = workdir_for(video, a.workdir)
    audio = media.extract_audio(video, wd / "audio.mp3")
    print(f"Audio extracted -> {audio}")
    print(f"Transcribing with '{a.engine}' engine...")
    t = transcribe.transcribe(audio, engine=a.engine, language=a.lang, model=a.model)
    jpath, tpath = transcribe.save(t, wd)
    print(f"{len(t['segments'])} segments, {t['duration']:.1f}s, language={t['language']}")
    print(f"-> {jpath}\n-> {tpath}")
    return 0


def cmd_tighten(a) -> int:
    video = Path(a.video)
    wd = workdir_for(video, a.workdir)
    t = transcribe.load(wd)
    plan = cuts.tighten_whole(t, max_gap=a.max_gap, keep_pause=a.keep_pause)
    out = wd / "cuts.tight.json"
    out.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    clips = cuts.resolve(plan, t)
    print(cuts.summary(clips))
    print(f"Original: {t['duration']:.1f}s  ->  cut list: {out}")
    return 0


def _clip_text(clip: cuts.Clip, t: dict) -> str:
    return " ".join(w["w"] for w in cuts.remap_words(clip.ranges, cuts.all_words(t)))


def cmd_check(a) -> int:
    video = Path(a.video)
    wd = workdir_for(video, a.workdir)
    t = transcribe.load(wd)
    clips = cuts.resolve(cuts.load_cuts(Path(a.cuts)), t)
    for c in clips:
        print(f"\n=== {c.name}  ({c.duration:.1f}s, {len(c.ranges)} pieces)")
        target = c.meta.get("target_seconds")
        if target:
            diff = c.duration - float(target)
            print(f"    target {target}s -> {'+' if diff >= 0 else ''}{diff:.1f}s")
        print("    " + _clip_text(c, t))
    return 0


def cmd_render(a) -> int:
    video = Path(a.video)
    wd = workdir_for(video, a.workdir)
    t = transcribe.load(wd)
    clips = cuts.resolve(cuts.load_cuts(Path(a.cuts)), t)
    if a.only:
        clips = [c for c in clips if c.name in set(a.only)]
        if not clips:
            print("No clip matches --only.", file=sys.stderr)
            return 2
    style = subtitles.Style(
        font=a.font, uppercase=a.uppercase, karaoke=not a.no_karaoke,
        highlight=a.highlight, position=a.position,
    )
    opts = RenderOptions(
        fmt=a.format, captions=a.captions, style=style,
        fonts_dir=Path(a.fonts_dir) if a.fonts_dir else None,
        loudnorm=not a.no_loudnorm, hw=a.hw, crf=a.crf, jobs=a.jobs,
        max_words=a.words, fps=a.fps,
    )
    out_dir = Path(a.out) if a.out else wd / "out"
    for c in clips:
        print(f"Rendering {c.name} ({c.duration:.1f}s, {len(c.ranges)} pieces)...")
        res = render_clip(video, c, t, out_dir, opts)
        print(f"  -> {res['video']}")
    return 0


def cmd_install_skill(a) -> int:
    text = resources.files("longcut").joinpath("skill/SKILL.md").read_text(encoding="utf-8")
    base = Path.home() / ".claude" if a.user else Path.cwd() / ".claude"
    dest = base / "skills" / "longcut" / "SKILL.md"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding="utf-8")
    print(f"Claude Code skill installed -> {dest}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="longcut",
        description="Turn long videos into short, subtitled summary clips.",
    )
    p.add_argument("--version", action="version", version=f"longcut {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp):
        sp.add_argument("video", help="source video file")
        sp.add_argument("--workdir", help="working folder (default: <video>.longcut/)")

    sp = sub.add_parser("transcribe", help="extract audio and transcribe with word timestamps")
    common(sp)
    sp.add_argument("--engine", choices=["local", "groq"], default="local")
    sp.add_argument("--lang", help="language code, e.g. es or en (default: auto-detect)")
    sp.add_argument("--model", help="model name (local default: small; groq: whisper-large-v3)")
    sp.set_defaults(func=cmd_transcribe)

    sp = sub.add_parser("tighten", help="cut list that keeps everything but dead air and fillers")
    common(sp)
    sp.add_argument("--max-gap", type=float, default=0.6, help="pauses longer than this are cut")
    sp.add_argument("--keep-pause", type=float, default=0.15, help="breathing room kept per cut")
    sp.set_defaults(func=cmd_tighten)

    sp = sub.add_parser("check", help="show duration and resulting text of each clip")
    common(sp)
    sp.add_argument("--cuts", required=True, help="cuts.json file")
    sp.set_defaults(func=cmd_check)

    sp = sub.add_parser("render", help="render the clips in a cuts.json")
    common(sp)
    sp.add_argument("--cuts", required=True, help="cuts.json file")
    sp.add_argument("--format", default="9x16", choices=["original", *FORMATS])
    sp.add_argument("--captions", default="burn", choices=["burn", "srt", "none"])
    sp.add_argument("--font", default="Arial", help="caption font family name")
    sp.add_argument("--fonts-dir", help="folder with .ttf/.otf files for the caption font")
    sp.add_argument("--uppercase", action="store_true", help="captions in capital letters")
    sp.add_argument("--no-karaoke", action="store_true", help="don't highlight the spoken word")
    sp.add_argument("--highlight", default="FFE14D", help="highlight color, RGB hex")
    sp.add_argument("--position", type=float, default=0.70, help="caption height, 0=top 1=bottom")
    sp.add_argument("--words", type=int, default=3, help="max words per caption")
    sp.add_argument("--no-loudnorm", action="store_true", help="skip loudness normalization")
    sp.add_argument("--hw", action="store_true", help="use Apple VideoToolbox encoder (macOS)")
    sp.add_argument("--crf", type=int, default=20, help="x264 quality (lower = better)")
    sp.add_argument("--fps", type=int, default=30)
    sp.add_argument("--jobs", type=int, default=2, help="pieces cut in parallel")
    sp.add_argument("--only", nargs="+", help="render only these clip names")
    sp.add_argument("--out", help="output folder (default: <workdir>/out)")
    sp.set_defaults(func=cmd_render)

    sp = sub.add_parser("install-skill", help="install the Claude Code skill")
    sp.add_argument("--user", action="store_true",
                    help="install in ~/.claude (all projects) instead of ./.claude")
    sp.set_defaults(func=cmd_install_skill)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (media.MediaError, transcribe.TranscribeError, cuts.CutsError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
