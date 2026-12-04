import pytest

from longcut import cuts


def test_ids_resolve_and_keep_order(transcript):
    plan = {"clips": [{"name": "s", "segments": [{"id": 2}, {"ids": [0, 1]}]}]}
    [clip] = cuts.resolve(plan, transcript)
    assert len(clip.ranges) == 2
    assert clip.ranges[0][0] == pytest.approx(9.0 - cuts.PAD_BEFORE)   # hook first
    assert clip.ranges[1][0] == pytest.approx(0.5 - cuts.PAD_BEFORE)


def test_contiguous_segments_merge():
    assert cuts.merge_contiguous([(0, 2), (2.01, 4), (1, 3)]) == [(0, 4), (1, 3)]


def test_tighten_drops_pause_and_filler(transcript):
    plan = {"clips": [{"name": "t", "tighten": True, "segments": [{"id": 1}]}]}
    [clip] = cuts.resolve(plan, transcript)
    kept = cuts.remap_words(clip.ranges, cuts.all_words(transcript))
    assert [w["w"] for w in kept] == ["This", "is", "the", "key", "idea."]
    assert clip.duration < 5.0 - 1.5          # the 1.9 s pause is gone


def test_raw_seconds_and_errors(transcript):
    plan = {"clips": [{"segments": [{"start": 1.0, "end": 2.0}]}]}
    [clip] = cuts.resolve(plan, transcript)
    assert clip.name == "clip-01"
    with pytest.raises(cuts.CutsError):
        cuts.resolve({"clips": [{"segments": [{"id": 99}]}]}, transcript)
    with pytest.raises(cuts.CutsError):
        cuts.resolve({"clips": []}, transcript)


def test_remap_words_offsets(transcript):
    words = cuts.all_words(transcript)
    out = cuts.remap_words([(9.0, 11.5), (0.5, 2.5)], words)
    assert out[0]["w"] == "Remember" and out[0]["start"] == 0.0
    hello = next(w for w in out if w["w"] == "Hello")
    assert hello["start"] == pytest.approx(2.5)


def test_tighten_whole(transcript):
    plan = cuts.tighten_whole(transcript)
    [clip] = cuts.resolve(plan, transcript)
    text = [w["w"] for w in cuts.remap_words(clip.ranges, cuts.all_words(transcript))]
    assert "um" not in text and len(text) == 11


def test_safe_names():
    assert cuts._safe_name("my clip/01") == "my-clip-01"
