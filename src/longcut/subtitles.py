"""Short-form captions (SRT + styled ASS) built from word timestamps."""

from __future__ import annotations

from dataclasses import dataclass

PUNCT_END = (".", "?", "!", "…", ",", ";", ":")


@dataclass
class Style:
    font: str = "Arial"
    size_ratio: float = 0.055      # font size as a fraction of video height
    primary: str = "FFFFFF"        # RGB hex
    highlight: str = "FFE14D"      # RGB hex for the word being spoken
    outline: str = "000000"
    outline_ratio: float = 0.06    # outline width as a fraction of font size
    position: float = 0.70         # vertical position of the baseline, 0 = top, 1 = bottom
    uppercase: bool = False
    karaoke: bool = True


def group_words(words, max_words: int = 3, max_chars: int = 22, max_gap: float = 0.45):
    """Split words into short caption chunks, breaking at punctuation and pauses."""
    groups, cur = [], []
    for w in words:
        if cur:
            gap = w["start"] - cur[-1]["end"]
            text_len = len(" ".join(x["w"] for x in cur + [w]))
            if (len(cur) >= max_words or text_len > max_chars or gap > max_gap
                    or cur[-1]["w"].endswith(PUNCT_END)):
                groups.append(cur)
                cur = []
        cur.append(w)
    if cur:
        groups.append(cur)
    return groups


def _srt_ts(t: float) -> str:
    ms = round(max(t, 0) * 1000)
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _clean(word: str, upper: bool) -> str:
    w = word.strip()
    return w.upper() if upper else w


def to_srt(words, style: Style | None = None, **group_kw) -> str:
    style = style or Style(karaoke=False)
    blocks = []
    for i, g in enumerate(group_words(words, **group_kw), 1):
        text = " ".join(_clean(w["w"], style.uppercase) for w in g)
        blocks.append(f"{i}\n{_srt_ts(g[0]['start'])} --> {_srt_ts(g[-1]['end'])}\n{text}\n")
    return "\n".join(blocks)


def _ass_ts(t: float) -> str:
    cs = round(max(t, 0) * 100)
    h, cs = divmod(cs, 360_000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _ass_color(rgb: str) -> str:
    rgb = rgb.lstrip("#")
    r, g, b = rgb[0:2], rgb[2:4], rgb[4:6]
    return f"&H00{b}{g}{r}".upper()


def _ass_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")")


def to_ass(words, width: int, height: int, style: Style | None = None, **group_kw) -> str:
    style = style or Style()
    size = max(12, int(height * style.size_ratio))
    outline = max(1, round(size * style.outline_ratio))
    margin_v = max(0, int(height * (1 - style.position)))
    margin_h = int(width * 0.08)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,{style.font},{size},{_ass_color(style.primary)},{_ass_color(style.highlight)},{_ass_color(style.outline)},&H80000000,-1,0,0,0,100,100,0,0,1,{outline},0,2,{margin_h},{margin_h},{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    hl = _ass_color(style.highlight)
    lines = []
    for g in group_words(words, **group_kw):
        tokens = [_ass_escape(_clean(w["w"], style.uppercase)) for w in g]
        if not style.karaoke:
            lines.append(_dialogue(g[0]["start"], g[-1]["end"], " ".join(tokens)))
            continue
        for i, w in enumerate(g):
            start = w["start"] if i else g[0]["start"]
            end = g[i + 1]["start"] if i + 1 < len(g) else g[-1]["end"]
            if end <= start:
                continue
            parts = [
                f"{{\\c{hl}}}{t}{{\\r}}" if j == i else t for j, t in enumerate(tokens)
            ]
            lines.append(_dialogue(start, end, " ".join(parts)))
    return header + "\n".join(lines) + "\n"


def _dialogue(start: float, end: float, text: str) -> str:
    return f"Dialogue: 0,{_ass_ts(start)},{_ass_ts(end)},Caption,,0,0,0,,{text}"
