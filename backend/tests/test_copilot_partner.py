"""Ortak mülakat: ikinci adayın sesi ve kime sorulduğu etiketlenir."""

import asyncio

import pytest

from app.llm.tagging import (
    ADDRESSEE_BOTH,
    ADDRESSEE_ME,
    ADDRESSEE_PARTNER,
    SPEAKER_INTERVIEWER,
    SPEAKER_PARTNER,
    Tag,
)
from app.profiles.models import ProfileInput
from tests.test_copilot_session import Harness, _settle

TO_PARTNER = Tag(SPEAKER_INTERVIEWER, ADDRESSEE_PARTNER)
TO_ME = Tag(SPEAKER_INTERVIEWER, ADDRESSEE_ME)
TO_BOTH = Tag(SPEAKER_INTERVIEWER, ADDRESSEE_BOTH)
PARTNER_SPEAKS = Tag(SPEAKER_PARTNER, None)


@pytest.fixture
def partner(repo):
    return repo.create(ProfileInput(name="Mehmet Özgür - Seaside", cv="Waiter in Sinop"))


@pytest.fixture
async def harness(repo, user_settings):
    instance = Harness(repo, user_settings)
    yield instance
    await instance.session.stop(notify=False)


async def _start(harness, profile, partner, auto_answer: bool = False) -> None:
    await harness.session.start(
        profile.id, "dual", auto_answer=auto_answer, partner_profile_id=partner.id
    )


async def _hear(harness, text: str) -> None:
    harness.factory.streams[1].emit(text)
    await _settle()


async def test_without_partner_nothing_is_tagged(harness, profile):
    await harness.session.start(profile.id, "dual")

    await _hear(harness, "Why us?")

    assert harness.llm.tag_calls == []
    assert harness.of_type("tag") == []
    assert harness.of_type("started")[0]["partner_name"] is None


async def test_started_reports_partner_name(harness, profile, partner):
    await _start(harness, profile, partner)

    assert harness.of_type("started")[0]["partner_name"] == "Mehmet Özgür"


async def test_unknown_partner_reports_error_but_interview_starts(harness, profile):
    await harness.session.start(profile.id, "dual", partner_profile_id=999)

    assert harness.of_type("error")[0]["message"] == "Ortak aday profili bulunamadı"
    assert harness.of_type("started")[0]["partner_name"] is None


async def test_unknown_partner_warning_comes_after_started(harness, profile):
    """Arayüz "started"dan önceki hatayı başarısız başlatma sayıp sesi kapatır."""
    await harness.session.start(profile.id, "dual", partner_profile_id=999)

    types = [message["type"] for message in harness.sent]
    assert types.index("started") < types.index("error")


async def test_partner_same_as_own_profile_is_ignored(harness, profile):
    await harness.session.start(profile.id, "dual", partner_profile_id=profile.id)

    await _hear(harness, "Why us?")

    assert harness.llm.tag_calls == []


async def test_interviewer_speech_is_tagged_with_addressee(harness, profile, partner):
    await _start(harness, profile, partner)
    harness.llm.tags = {"Ozgur, why Seaside?": TO_PARTNER}

    await _hear(harness, "Ozgur, why Seaside?")

    utterance_id = harness.of_type("transcript")[0]["id"]
    assert harness.of_type("tag") == [
        {"type": "tag", "id": utterance_id, "speaker": "interviewer", "addressee": "partner"}
    ]
    me, partner_name, recent, text = harness.llm.tag_calls[0]
    assert (me, partner_name, recent, text) == (profile.name, partner.name, (), "Ozgur, why Seaside?")


async def test_mic_speech_is_not_tagged(harness, profile, partner):
    await _start(harness, profile, partner)

    harness.factory.streams[0].emit("I am Alex")
    await _settle()

    assert harness.llm.tag_calls == []


async def test_recent_transcript_is_sent_with_readable_labels(harness, profile, partner):
    await _start(harness, profile, partner)
    harness.llm.tags = {"Ozgur, why Seaside?": TO_PARTNER, "I love the sea.": PARTNER_SPEAKS}
    await _hear(harness, "Ozgur, why Seaside?")
    await _hear(harness, "I love the sea.")

    await _hear(harness, "Nice.")

    assert harness.llm.tag_calls[2][2] == (
        ("Interviewer (to Mehmet Özgür)", "Ozgur, why Seaside?"),
        ("Mehmet Özgür", "I love the sea."),
    )


async def test_partner_speech_is_relabelled_in_answer_history(harness, profile, partner):
    await _start(harness, profile, partner)
    harness.llm.tags = {
        "Ozgur, why Seaside?": TO_PARTNER,
        "I love the sea.": PARTNER_SPEAKS,
        "And you, Alex?": TO_ME,
    }
    await _hear(harness, "Ozgur, why Seaside?")
    await _hear(harness, "I love the sea.")
    await _hear(harness, "And you, Alex?")

    await harness.session.generate_answer()
    await _settle()

    assert harness.llm.answer_calls[0][1] == (
        ("them", "[to Mehmet Özgür] Ozgur, why Seaside?"),
        ("partner", "I love the sea."),
        ("them", "[to the candidate] And you, Alex?"),
    )
    tags = {m["id"]: m["speaker"] for m in harness.of_type("tag")}
    assert list(tags.values()) == ["interviewer", "partner", "interviewer"]


async def test_auto_answer_does_not_wait_for_tags(harness, profile, partner):
    await _start(harness, profile, partner, auto_answer=True)
    harness.llm.tag_gate = asyncio.Event()

    await _hear(harness, "Ozgur, why Seaside?")

    assert len(harness.llm.answer_calls) == 1
    assert len(harness.of_type("answer_done")) == 1
    harness.llm.tag_gate.set()


async def test_auto_answer_is_not_blocked_by_addressee(harness, profile, partner):
    await _start(harness, profile, partner, auto_answer=True)
    harness.llm.tags = {"Ozgur, why Seaside?": TO_PARTNER}

    await _hear(harness, "Ozgur, why Seaside?")

    assert len(harness.llm.answer_calls) == 1


async def test_answer_start_has_no_partner_flag(harness, profile, partner):
    await _start(harness, profile, partner)
    harness.llm.tags = {"Ozgur, why Seaside?": TO_PARTNER}
    await _hear(harness, "Ozgur, why Seaside?")

    await harness.session.generate_answer()
    await _settle()

    assert harness.of_type("answer_start") == [{"type": "answer_start", "id": 1}]


async def test_later_answers_see_partner_speech_in_history(harness, profile, partner):
    await _start(harness, profile, partner, auto_answer=True)
    harness.llm.tags = {"Why do you two want to come?": TO_BOTH, "I love the sea.": PARTNER_SPEAKS}
    await _hear(harness, "Why do you two want to come?")
    await _hear(harness, "I love the sea.")

    await harness.session.generate_answer()
    await _settle()

    assert harness.llm.answer_calls[-1][1][-1] == ("partner", "I love the sea.")


async def test_tag_failure_falls_back_and_reports_once(harness, profile, partner):
    await _start(harness, profile, partner, auto_answer=True)
    harness.llm.tag_fail = True

    await _hear(harness, "Why Seaside?")
    await _hear(harness, "And why now?")

    errors = [m["message"] for m in harness.of_type("error")]
    assert errors == ["Konuşmacı etiketlenemedi: proxy kapalı"]
    assert harness.of_type("tag") == []
    assert len(harness.llm.answer_calls) == 2


async def test_partner_speech_is_still_translated(harness, profile, partner):
    await _start(harness, profile, partner)
    harness.llm.tags = {"I love the sea.": PARTNER_SPEAKS}

    await _hear(harness, "I love the sea.")

    assert [m["text"] for m in harness.of_type("translation")] == ["TR:I love the sea."]
