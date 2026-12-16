from app.llm.tagging import (
    ADDRESSEE_BOTH,
    ADDRESSEE_ME,
    ADDRESSEE_PARTNER,
    ADDRESSEE_UNCLEAR,
    FALLBACK_TAG,
    SPEAKER_INTERVIEWER,
    SPEAKER_PARTNER,
    Tag,
    build_tag_user_message,
    parse_tag,
    person_name,
)
from app.profiles.models import Profile

TIMESTAMP = "2026-12-14 00:00:00"


def _profile(name: str, cv: str = "") -> Profile:
    return Profile(id=1, name=name, cv=cv, created_at=TIMESTAMP, updated_at=TIMESTAMP)


def test_person_name_takes_part_before_dash():
    assert person_name(_profile("Mehmet Özgür - Seaside Inflatable Park")) == "Mehmet Özgür"


def test_person_name_keeps_whole_name_without_dash():
    assert person_name(_profile("Alex")) == "Alex"


def test_parse_tag_reads_interviewer_question_to_partner():
    raw = '{"speaker": "interviewer", "addressee": "partner"}'

    assert parse_tag(raw) == Tag(SPEAKER_INTERVIEWER, ADDRESSEE_PARTNER)


def test_parse_tag_ignores_text_around_json():
    raw = 'Sure:\n```json\n{"speaker": "INTERVIEWER", "addressee": "Both"}\n```'

    assert parse_tag(raw) == Tag(SPEAKER_INTERVIEWER, ADDRESSEE_BOTH)


def test_parse_tag_partner_speech_has_no_addressee():
    raw = '{"speaker": "partner", "addressee": "me"}'

    assert parse_tag(raw) == Tag(SPEAKER_PARTNER, None)


def test_parse_tag_unknown_addressee_becomes_unclear():
    raw = '{"speaker": "interviewer", "addressee": "everyone"}'

    assert parse_tag(raw) == Tag(SPEAKER_INTERVIEWER, ADDRESSEE_UNCLEAR)


def test_parse_tag_falls_back_on_garbage():
    assert parse_tag("I think it is the interviewer") == FALLBACK_TAG
    assert parse_tag('{"speaker": "nobody"}') == FALLBACK_TAG
    assert parse_tag("{not json}") == FALLBACK_TAG


def test_fallback_tag_keeps_todays_behaviour():
    assert FALLBACK_TAG == Tag(SPEAKER_INTERVIEWER, ADDRESSEE_UNCLEAR)


def test_build_tag_user_message_includes_both_candidates_and_transcript():
    me = _profile("Alex - Seaside", cv="Waiter in Didim")
    partner = _profile("Mehmet Özgür - Seaside", cv="Waiter in Sinop")
    recent = (("Interviewer (to Alex)", "Why Seaside?"), ("Alex", "Because I like the sea."))

    message = build_tag_user_message(me, partner, recent, "And you, Ozgur?")

    assert "Alex" in message and "Waiter in Didim" in message
    assert "Mehmet Özgür" in message and "Waiter in Sinop" in message
    assert "Interviewer (to Alex): Why Seaside?" in message
    assert "<new_segment>\nAnd you, Ozgur?\n</new_segment>" in message


def test_build_tag_user_message_truncates_long_backgrounds():
    long_cv = "x" * 10_000
    me = _profile("Alex", cv=long_cv)
    partner = _profile("Ozgur", cv=long_cv)

    message = build_tag_user_message(me, partner, (), "Hello")

    assert len(message) < 6_000


def test_addressee_constants_are_distinct():
    values = {ADDRESSEE_ME, ADDRESSEE_PARTNER, ADDRESSEE_BOTH, ADDRESSEE_UNCLEAR}

    assert len(values) == 4


def test_build_tag_user_message_lists_every_name_part_as_alias():
    me = _profile("Alex - Seaside")
    partner = _profile("Mehmet Özgür - Seaside")

    message = build_tag_user_message(me, partner, (), "Mehmet, have you been abroad?")

    assert 'also_called="Mehmet Özgür, Mehmet, Özgür"' in message
    assert 'also_called="Alex"' in message


def test_tag_system_explains_name_parts():
    from app.llm.tagging import TAG_SYSTEM

    assert "any part of their full name" in TAG_SYSTEM
