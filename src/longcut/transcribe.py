"""Speech-to-text with word timestamps.

Two engines:
  * local  - faster-whisper on your own machine. Nothing leaves your computer.
  * groq   - Whisper hosted on Groq's API (fast). Requires GROQ_API_KEY. Audio is uploaded.

Both produce the same normalized transcript:

{
  "language": "es",
  "duration": 812.4,
  "engine": "local:small",
  "segments": [
    {"id": 0, "start": 0.52, "end": 4.1, "text": "...",
     "words": [{"w": "Hola", "start": 0.52, "end": 0.8}, ...]}
  ]
}
"""

from __future__ import annotations

import json
import os
from pathlib import Path

GROQ_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
GROQ_MAX_BYTES = 25 * 1024 * 1024


class TranscribeError(RuntimeError):
    pass


def transcribe(audio: Path, engine: str = "local", language: str | None = None,
               model: str | None = None) -> dict:
    if engine == "local":
        return _local(audio, language, model or "small")
    if engine == "groq":
        return _groq(audio, language, model or "whisper-large-v3")
    raise TranscribeError(f"Unknown engine '{engine}'. Use 'local' or 'groq'.")


def _local(audio: Path, language: str | None, model_name: str) -> dict:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:  # pragma: no cover - depends on optional extra
        raise TranscribeError(
            "The local engine needs faster-whisper: pip install 'longcut[local]'"
        ) from exc

    model = WhisperModel(model_name, device="auto", compute_type="int8")
    segs, info = model.transcribe(
        str(audio), language=language, word_timestamps=True, vad_filter=True
    )
    segments = []
    for i, s in enumerate(segs):
        words = [
            {"w": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)}
            for w in (s.words or []) if w.word.strip()
        ]
        segments.append({
            "id": i, "start": round(s.start, 3), "end": round(s.end, 3),
            "text": s.text.strip(), "words": words,
        })
    return {
        "language": info.language,
        "duration": round(info.duration, 3),
        "engine": f"local:{model_name}",
        "segments": segments,
    }


def _groq(audio: Path, language: str | None, model_name: str) -> dict:
    import requests

    key = os.environ.get("GROQ_API_KEY")
    if not key:
        raise TranscribeError("Set the GROQ_API_KEY environment variable to use the groq engine.")
    if audio.stat().st_size > GROQ_MAX_BYTES:
        raise TranscribeError(
            "Audio is larger than 25 MB. Use the local engine or split the video first."
        )
    data = [
        ("model", model_name),
        ("response_format", "verbose_json"),
        ("timestamp_granularities[]", "word"),
        ("timestamp_granularities[]", "segment"),
    ]
    if language:
        data.append(("language", language))
    with audio.open("rb") as fh:
        resp = requests.post(
            GROQ_URL,
            headers={"Authorization": f"Bearer {key}"},
            data=data,
            files={"file": (audio.name, fh, "audio/mpeg")},
            timeout=600,
        )
    if resp.status_code != 200:
        raise TranscribeError(f"Groq API error {resp.status_code}: {resp.text[:300]}")
    payload = resp.json()
    return normalize_verbose_json(payload, engine=f"groq:{model_name}")


def normalize_verbose_json(payload: dict, engine: str) -> dict:
    """Convert OpenAI-style verbose_json (segments + top-level words) to our format."""
    raw_words = [
        {"w": str(w.get("word", "")).strip(), "start": float(w["start"]), "end": float(w["end"])}
        for w in payload.get("words", []) if str(w.get("word", "")).strip()
    ]
    segments = []
    wi = 0
    for i, s in enumerate(payload.get("segments", [])):
        start, end = float(s["start"]), float(s["end"])
        words = []
        while wi < len(raw_words) and raw_words[wi]["start"] < end:
            if raw_words[wi]["end"] > start - 0.05:
                words.append(raw_words[wi])
            wi += 1
        segments.append({
            "id": i, "start": round(start, 3), "end": round(end, 3),
            "text": str(s.get("text", "")).strip(), "words": words,
        })
    return {
        "language": payload.get("language"),
        "duration": float(payload.get("duration") or (segments[-1]["end"] if segments else 0)),
        "engine": engine,
        "segments": segments,
    }


def fmt_ts(t: float) -> str:
    h, rem = divmod(max(t, 0.0), 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:05.2f}"


def readable(transcript: dict) -> str:
    """Numbered, timestamped transcript meant to be read by a human or by Claude."""
    lines = []
    for s in transcript["segments"]:
        lines.append(f"[{s['id']:03d}] {fmt_ts(s['start'])} - {fmt_ts(s['end'])}  {s['text']}")
    return "\n".join(lines) + "\n"


def save(transcript: dict, workdir: Path) -> tuple[Path, Path]:
    workdir.mkdir(parents=True, exist_ok=True)
    jpath = workdir / "transcript.json"
    tpath = workdir / "transcript.txt"
    jpath.write_text(json.dumps(transcript, ensure_ascii=False, indent=1), encoding="utf-8")
    tpath.write_text(readable(transcript), encoding="utf-8")
    return jpath, tpath


def load(workdir: Path) -> dict:
    jpath = workdir / "transcript.json"
    if not jpath.exists():
        raise TranscribeError(f"No transcript at {jpath}. Run 'longcut transcribe' first.")
    return json.loads(jpath.read_text(encoding="utf-8"))
