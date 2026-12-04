"""End-to-end render on a synthetic video. Skipped when ffmpeg is not installed."""

import shutil
import subprocess

import pytest

from longcut import cuts
from longcut.media import probe
from longcut.render import RenderOptions, render_clip

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


@pytest.fixture
def video(tmp_path):
    path = tmp_path / "talk.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error",
        "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=12",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=12",
        "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", str(path),
    ], check=True)
    return path


@pytest.mark.parametrize("captions", ["burn", "none"])
def test_render_vertical(video, transcript, tmp_path, captions):
    plan = {"clips": [{"name": "sum", "tighten": True,
                       "segments": [{"id": 2}, {"ids": [0, 1]}]}]}
    [clip] = cuts.resolve(plan, transcript)
    res = render_clip(video, clip, transcript, tmp_path / "out",
                      RenderOptions(captions=captions, jobs=2))
    info = probe(tmp_path / "out" / "sum.mp4")
    assert (info.width, info.height) == (1080, 1920)
    assert info.has_audio
    assert info.duration == pytest.approx(clip.duration, abs=0.25)
    assert (tmp_path / "out" / "sum.ranges.txt").exists()
    assert ("srt" in res) == (captions == "burn")
