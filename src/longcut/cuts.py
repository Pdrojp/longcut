"""Cut lists: what to keep from the source video, and in which order.

cuts.json looks like this (see examples/cuts.example.json):

{
  "clips": [
    {
      "name": "summary-60s",
      "tighten": true,
      "segments": [
        {"ids": [41, 43]},          # transcript segments 41..43 (inclusive)
        {"id": 2},                  # a single segment
        {"start": 95.2, "end": 101.0}  # raw seconds, when a segment boundary is not precise enough
      ]
    }
  ]
}

Segments play in the order listed, so a summary can open with its strongest line (the hook)
even if that line was said late in the original video.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

PAD_BEFORE = 0.06
PAD_AFTER = 0.14

FILLERS = {
    "eh", "ehh", "ehm", "em", "emm", "mm", "mmm", "hmm", "ah", "ahh",
    "um", "umm", "uh", "uhh", "er", "erm",
}


class CutsError(ValueError):
    pass


@dataclass
class Clip:
    name: str
    ranges: list[tuple[float, float]]
    title: str | None = None
    meta: dict = field(default_factory=dict)

    @property
    def duration(self) -> float:
        return sum(e - s for s, e in self.ranges)


def load_cuts(path: Path) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CutsError(f"{path} is not valid JSON: {exc}") from exc


def resolve(cuts: dict, transcript: dict, *, max_gap: float = 0.6,
            keep_pause: float = 0.15) -> list[Clip]:
    segs = {s["id"]: s for s in transcript["segments"]}
    duration = float(transcript.get("duration") or 0) or max(
        (s["end"] for s in transcript["segments"]), default=0.0)
    words = all_words(transcript)

    clips = cuts.get("clips")
    if not clips:
        raise CutsError("cuts.json needs a non-empty 'clips' list.")

    out: list[Clip] = []
    for n, c in enumerate(clips):
        name = c.get("name") or f"clip-{n + 1:02d}"
        ranges: list[tuple[float, float]] = []
        for item in c.get("segments", []):
            ranges.append(_item_range(item, segs, name))
        if not ranges:
            raise CutsError(f"Clip '{name}' has no segments.")
        ranges = [_pad(s, e, duration) for s, e in ranges]
        ranges = merge_contiguous(ranges)
        if c.get("tighten"):
            ranges = tighten(ranges, words, max_gap=float(c.get("max_gap", max_gap)),
                             keep_pause=float(c.get("keep_pause", keep_pause)))
        out.append(Clip(name=_safe_name(name), ranges=ranges, title=c.get("title"),
                        meta={k: v for k, v in c.items() if k not in ("segments",)}))
    return out


def _item_range(item: dict, segs: dict, clip: str) -> tuple[float, float]:
    if "ids" in item:
        a, b = item["ids"]
        if a > b:
            a, b = b, a
        missing = [i for i in (a, b) if i not in segs]
        if missing:
            raise CutsError(f"Clip '{clip}': segment ids {missing} not in transcript.")
        return segs[a]["start"], segs[b]["end"]
    if "id" in item:
        if item["id"] not in segs:
            raise CutsError(f"Clip '{clip}': segment id {item['id']} not in transcript.")
        s = segs[item["id"]]
        return s["start"], s["end"]
    if "start" in item and "end" in item:
        s, e = float(item["start"]), float(item["end"])
        if e <= s:
            raise CutsError(f"Clip '{clip}': end must be after start ({s} -> {e}).")
        return s, e
    raise CutsError(f"Clip '{clip}': each segment needs 'ids', 'id', or 'start'+'end'.")


def _pad(s: float, e: float, duration: float) -> tuple[float, float]:
    s = max(0.0, s - PAD_BEFORE)
    e = e + PAD_AFTER
    if duration:
        e = min(duration, e)
    return round(s, 3), round(e, 3)


def merge_contiguous(ranges: list[tuple[float, float]], tol: float = 0.05):
    """Merge a range into the previous one only when it continues it in time.

    Order is preserved on purpose: a range that jumps back in time starts a new piece.
    """
    merged: list[tuple[float, float]] = []
    for s, e in ranges:
        # small overlaps come from padding; a bigger jump back is a deliberate reorder
        if merged and merged[-1][1] - 0.5 <= s <= merged[-1][1] + tol:
            ps, pe = merged[-1]
            merged[-1] = (ps, max(pe, e))
        else:
            merged.append((s, e))
    return merged


def all_words(transcript: dict) -> list[dict]:
    return [w for s in transcript["segments"] for w in s.get("words", [])]


def is_filler(word: str) -> bool:
    return word.lower().strip(".,;:!?¡¿\"'…-") in FILLERS


def tighten(ranges, words, *, max_gap: float = 0.6, keep_pause: float = 0.15):
    """Inside each range, drop pauses longer than max_gap and filler words (eh, um...)."""
    out: list[tuple[float, float]] = []
    for rs, re_ in ranges:
        inside = [w for w in words if w["start"] >= rs - 0.01 and w["end"] <= re_ + 0.01]
        if not inside:
            out.append((rs, re_))
            continue
        islands: list[list[dict]] = []
        cur: list[dict] = []
        for w in inside:
            if is_filler(w["w"]):
                if cur:
                    islands.append(cur)
                cur = []
                continue
            if cur and w["start"] - cur[-1]["end"] > max_gap:
                islands.append(cur)
                cur = []
            cur.append(w)
        if cur:
            islands.append(cur)
        for isl in islands:
            s = max(rs, isl[0]["start"] - keep_pause / 2)
            e = min(re_, isl[-1]["end"] + keep_pause)
            if out and s < out[-1][1] and s >= out[-1][0]:
                s = out[-1][1]
            if e - s > 0.05:
                out.append((round(s, 3), round(e, 3)))
    return merge_contiguous(out, tol=0.0)


def tighten_whole(transcript: dict, *, max_gap: float = 0.6, keep_pause: float = 0.15) -> dict:
    """Build a cuts dict that keeps the whole video but removes dead air and fillers."""
    segs = transcript["segments"]
    if not segs:
        raise CutsError("Transcript is empty.")
    return {
        "clips": [{
            "name": "tight",
            "tighten": True,
            "max_gap": max_gap,
            "segments": [{"ids": [segs[0]["id"], segs[-1]["id"]]}],
        }]
    }


def remap_words(ranges, words):
    """Map source-time words onto the output timeline of the concatenated ranges."""
    mapped = []
    offset = 0.0
    for s, e in ranges:
        for w in words:
            mid = (w["start"] + w["end"]) / 2
            if s <= mid <= e:
                ws = max(w["start"], s) - s + offset
                we = min(w["end"], e) - s + offset
                mapped.append({"w": w["w"], "start": round(ws, 3), "end": round(we, 3)})
        offset += e - s
    return mapped


def _safe_name(name: str) -> str:
    keep = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in name.strip())
    return keep.strip("-") or "clip"


def summary(clips: list[Clip]) -> str:
    lines = []
    for c in clips:
        lines.append(f"{c.name}: {c.duration:6.1f}s in {len(c.ranges)} piece(s)")
    return "\n".join(lines)
