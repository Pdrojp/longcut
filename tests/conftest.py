import pytest


def _w(word, start, end):
    return {"w": word, "start": start, "end": end}


@pytest.fixture
def transcript():
    """Three segments with a long pause and a filler word in the middle one."""
    return {
        "language": "en",
        "duration": 12.0,
        "engine": "test",
        "segments": [
            {"id": 0, "start": 0.5, "end": 2.5, "text": "Hello and welcome.",
             "words": [_w("Hello", 0.5, 0.9), _w("and", 1.0, 1.2), _w("welcome.", 1.3, 2.5)]},
            {"id": 1, "start": 3.0, "end": 8.0, "text": "This um is the key idea.",
             "words": [_w("This", 3.0, 3.3), _w("um", 3.4, 3.8), _w("is", 3.9, 4.1),
                       _w("the", 6.0, 6.2), _w("key", 6.3, 6.6), _w("idea.", 6.7, 8.0)]},
            {"id": 2, "start": 9.0, "end": 11.5, "text": "Remember this number.",
             "words": [_w("Remember", 9.0, 9.6), _w("this", 9.7, 10.0),
                       _w("number.", 10.1, 11.5)]},
        ],
    }
