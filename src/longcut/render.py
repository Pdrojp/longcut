"""Render clips: cut pieces, join them, reframe, burn captions.

Each piece is cut on its own (accurate seek) into a lossless-audio intermediate, then the
pieces are joined without re-encoding, and a final pass adds captions and loudness
normalization. This keeps memory flat even when a summary reorders parts of a long video.
"""

from __future__ import annotations

import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from . import subtitles
from .cuts import Clip, all_words, remap_words
from .media import VideoInfo, probe, require_ffmpeg, run

FORMATS = {
    "9x16": (1080, 1920),
    "4x5": (1080, 1350),
    "1x1": (1080, 1080),
    "16x9": (1920, 1080),
}


@dataclass
class RenderOptions:
    fmt: str = "9x16"
    captions: str = "burn"          # burn | srt | none
    style: subtitles.Style | None = None
    fonts_dir: Path | None = None
    loudnorm: bool = True
    hw: bool = False                # Apple VideoToolbox encoder
    crf: int = 20
    jobs: int = 2
    max_words: int = 3
    fps: int = 30


def target_size(fmt: str, info: VideoInfo) -> tuple[int, int]:
    if fmt == "original":
        return info.width - info.width % 2, info.height - info.height % 2
    if fmt not in FORMATS:
        raise ValueError(f"Unknown format '{fmt}'. Choose from: original, {', '.join(FORMATS)}")
    return FORMATS[fmt]


def _vcodec(opts: RenderOptions, intermediate: bool) -> list[str]:
    if opts.hw:
        return ["-c:v", "h264_videotoolbox", "-q:v", "75" if intermediate else "65",
                "-pix_fmt", "yuv420p"]
    crf = max(opts.crf - 4, 12) if intermediate else opts.crf
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p"]


def render_clip(src: Path, clip: Clip, transcript: dict, out_dir: Path,
                opts: RenderOptions) -> dict:
    require_ffmpeg()
    info = probe(src)
    width, height = target_size(opts.fmt, info)
    out_dir.mkdir(parents=True, exist_ok=True)
    frame = (f"scale={width}:{height}:force_original_aspect_ratio=increase,"
             f"crop={width}:{height},setsar=1")

    with tempfile.TemporaryDirectory(prefix="longcut-") as tmp_s:
        tmp = Path(tmp_s)

        def cut(i_rng):
            i, (s, e) = i_rng
            piece = tmp / f"p{i:04d}.mkv"
            cmd = ["ffmpeg", "-y", "-v", "error", "-ss", f"{s:.3f}", "-i", str(src),
                   "-t", f"{e - s:.3f}", "-vf", frame, "-r", str(opts.fps),
                   *_vcodec(opts, intermediate=True)]
            cmd += (["-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2"] if info.has_audio
                    else ["-an"])
            run(cmd + [str(piece)])
            return piece

        with ThreadPoolExecutor(max_workers=max(1, opts.jobs)) as pool:
            pieces = list(pool.map(cut, enumerate(clip.ranges)))

        listing = tmp / "list.txt"
        listing.write_text("".join(f"file '{p.name}'\n" for p in pieces), encoding="utf-8")
        joined = tmp / "joined.mkv"
        run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", listing.name,
             "-c", "copy", joined.name], cwd=tmp)

        words = remap_words(clip.ranges, all_words(transcript))
        style = opts.style or subtitles.Style()
        result = {"clip": clip.name, "duration": round(clip.duration, 2),
                  "pieces": len(clip.ranges)}

        if opts.captions in ("srt", "burn") and words:
            srt = out_dir / f"{clip.name}.srt"
            srt.write_text(subtitles.to_srt(words, style, max_words=max(opts.max_words, 6),
                                            max_chars=42), encoding="utf-8")
            result["srt"] = str(srt)

        vf = []
        if opts.captions == "burn" and words:
            ass_name = "captions.ass"
            (tmp / ass_name).write_text(
                subtitles.to_ass(words, width, height, style, max_words=opts.max_words),
                encoding="utf-8")
            sub = f"subtitles=filename={ass_name}"
            if opts.fonts_dir:
                shutil.copytree(opts.fonts_dir, tmp / "fonts", dirs_exist_ok=True)
                sub += ":fontsdir=fonts"
            vf.append(sub)

        out_mp4 = out_dir / f"{clip.name}.mp4"
        final = ["ffmpeg", "-y", "-v", "error", "-i", joined.name]
        if vf:
            final += ["-vf", ",".join(vf), *_vcodec(opts, intermediate=False)]
        else:
            final += ["-c:v", "copy"]
        if info.has_audio:
            if opts.loudnorm:
                final += ["-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000"]
            final += ["-c:a", "aac", "-b:a", "192k"]
        final += ["-movflags", "+faststart", str(out_mp4.resolve())]
        run(final, cwd=tmp)

    ranges_txt = out_dir / f"{clip.name}.ranges.txt"
    ranges_txt.write_text(
        "# source_start\tsource_end\t(seconds in the original video)\n"
        + "".join(f"{s:.3f}\t{e:.3f}\n" for s, e in clip.ranges), encoding="utf-8")
    result["video"] = str(out_mp4)
    return result
