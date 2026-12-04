from longcut import subtitles, transcribe
from longcut.cuts import all_words


def test_grouping_breaks_on_punctuation(transcript):
    groups = subtitles.group_words(all_words(transcript), max_words=3)
    assert [w["w"] for w in groups[0]] == ["Hello", "and", "welcome."]
    assert all(len(g) <= 3 for g in groups)


def test_srt_format(transcript):
    srt = subtitles.to_srt(all_words(transcript)[:3])
    assert srt.startswith("1\n00:00:00,500 --> 00:00:02,500\nHello and welcome.")


def test_ass_karaoke_and_escape():
    words = [{"w": "{hi}", "start": 0, "end": 0.5}, {"w": "there", "start": 0.5, "end": 1}]
    ass = subtitles.to_ass(words, 1080, 1920, subtitles.Style(uppercase=True))
    assert "PlayResY: 1920" in ass
    assert ass.count("Dialogue:") == 2
    assert "(HI)" in ass and "{hi}" not in ass
    assert "\\c&H004DE1FF" in ass        # FFE14D in ASS BGR order


def test_normalize_verbose_json():
    payload = {
        "language": "spanish", "duration": 3.0,
        "segments": [{"start": 0.0, "end": 1.5, "text": " Hola mundo"},
                     {"start": 1.5, "end": 3.0, "text": " Adiós"}],
        "words": [{"word": "Hola", "start": 0.1, "end": 0.5},
                  {"word": "mundo", "start": 0.6, "end": 1.4},
                  {"word": "Adiós", "start": 1.6, "end": 2.5}],
    }
    t = transcribe.normalize_verbose_json(payload, engine="groq:test")
    assert [len(s["words"]) for s in t["segments"]] == [2, 1]
    assert t["segments"][0]["text"] == "Hola mundo"
    assert "[001] 00:00:01.50" in transcribe.readable(t)
