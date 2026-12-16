import json

from app.config import Settings
from app.stt.deepgram import build_url, parse_message


def _results(transcript, words=(), is_final=True):
    return json.dumps(
        {
            "type": "Results",
            "is_final": is_final,
            "channel": {"alternatives": [{"transcript": transcript, "words": list(words)}]},
        }
    )


def test_parses_final_transcript_with_dominant_speaker():
    words = [{"word": "tell", "speaker": 1}, {"word": "me", "speaker": 1}, {"word": "ok", "speaker": 0}]

    event = parse_message(_results("Tell me ok", words))

    assert (event.text, event.is_final, event.speaker) == ("Tell me ok", True, 1)


def test_speaker_is_none_without_diarization():
    event = parse_message(_results("Hello", [{"word": "hello"}], is_final=False))

    assert event.speaker is None
    assert event.is_final is False


def test_ignores_empty_non_result_and_invalid_messages():
    assert parse_message(_results("  ")) is None
    assert parse_message(json.dumps({"type": "Metadata"})) is None
    assert parse_message("not json") is None
    assert parse_message(json.dumps({"type": "Results", "channel": {"alternatives": []}})) is None


def test_build_url_sets_diarization_and_language():
    settings = Settings(_env_file=None, interview_language="en")

    assert "diarize=true" in build_url(settings, diarize=True)
    assert "diarize=false" in build_url(settings, diarize=False)
    assert "language=en" in build_url(settings, diarize=False)
    assert "sample_rate=16000" in build_url(settings, diarize=False)
