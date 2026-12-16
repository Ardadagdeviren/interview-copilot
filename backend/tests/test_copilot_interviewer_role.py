"""Mülakatçı rolü: Copilot kullanıcısı mülakatçıdır, ekranına okuyacağı cümle gelir."""

import asyncio
import random

import pytest

from app.copilot.session import CopilotSession
from app.interviewers.models import InterviewerInput
from app.interviewers.repository import InterviewerRepository
from tests.fakes import FakeInterviewerLlm, FakeSttFactory

SETTLE_SECONDS = 0.05
PAUSE_SECONDS = 0.01
OPENING = ("Hi, I'm Emily from the park. ", "How are you?")
QUESTION = ("Great! ", "Tell me about yourself.")
GOODBYE = ("Thanks, bye! ", "[END]")


async def _settle() -> None:
    await asyncio.sleep(SETTLE_SECONDS)


@pytest.fixture
def interviewers(settings, repo) -> InterviewerRepository:
    return InterviewerRepository(settings.db_path)


@pytest.fixture
def interviewer(interviewers):
    notes = "QUESTIONS:\n1. Tell me about yourself. (always)\n2. Why us?\n3. Dates?"
    return interviewers.create(
        InterviewerInput(name="Emily", company="Park", notes=notes, question_count=3)
    )


class Harness:
    def __init__(self, repo, interviewers, user_settings, turns=(OPENING, QUESTION)):
        self.sent: list[dict] = []
        self.factory = FakeSttFactory()
        self.llm = FakeInterviewerLlm(turns)
        self.session = CopilotSession(
            self._send,
            self.factory,
            self.llm,
            repo,
            user_settings,
            interviewers=interviewers,
            answer_pause_seconds=PAUSE_SECONDS,
            rng=random.Random(0),
        )

    async def _send(self, message: dict) -> None:
        self.sent.append(message)

    def of_type(self, message_type: str) -> list[dict]:
        return [message for message in self.sent if message["type"] == message_type]

    def lines(self) -> list[str]:
        texts: dict[int, str] = {}
        for message in self.of_type("answer_delta"):
            texts[message["id"]] = texts.get(message["id"], "") + message["text"]
        return list(texts.values())


@pytest.fixture
async def make(repo, interviewers, user_settings):
    created: list[Harness] = []

    def build(**kwargs) -> Harness:
        harness = Harness(repo, interviewers, user_settings, **kwargs)
        created.append(harness)
        return harness

    yield build
    for harness in created:
        await harness.session.stop(notify=False)


async def test_start_as_interviewer_writes_opening_line(make, interviewer, profile):
    harness = make()

    await harness.session.start(profile.id, "dual", interviewer_id=interviewer.id)
    await _settle()

    started = harness.of_type("started")[0]
    assert started["role"] == "interviewer"
    assert started["interviewer"] == {"id": interviewer.id, "name": "Emily"}
    assert harness.lines() == ["Hi, I'm Emily from the park. How are you?"]
    assert harness.of_type("answer_done")[0]["is_final"] is False
    translation = harness.of_type("answer_translation")[0]
    assert translation["text"] == "TR:Hi, I'm Emily from the park. How are you?"
    system, _, _ = harness.llm.interviewer_calls[0]
    assert "5 yıl Python" in "\n".join(block["text"] for block in system)


async def test_interviewer_role_works_without_candidate_profile(make, interviewer):
    harness = make()

    await harness.session.start(None, "dual", interviewer_id=interviewer.id)
    await _settle()

    assert harness.of_type("started")[0]["profile"] is None
    assert len(harness.lines()) == 1


async def test_unknown_interviewer_reports_error(make, profile):
    harness = make()

    await harness.session.start(profile.id, "dual", interviewer_id=999)

    assert harness.of_type("error")[0]["message"] == "Seçilen mülakatçı bulunamadı"
    assert harness.factory.streams == []


async def test_next_line_comes_when_candidate_finishes(make, interviewer):
    harness = make()
    await harness.session.start(None, "dual", interviewer_id=interviewer.id)
    await _settle()
    mic, system = harness.factory.streams

    mic.emit("Hi, I'm Emily from the park. How are you?")
    system.emit("I'm fine, thank you.")
    await _settle()

    assert harness.lines()[-1] == "Great! Tell me about yourself."
    question, answer, _ = harness.llm.answer_done_calls[0]
    assert question == "Hi, I'm Emily from the park. How are you?"
    assert answer == "I'm fine, thank you."
    _, messages, _ = harness.llm.interviewer_calls[1]
    assert messages[1] == {"role": "assistant", "content": "Hi, I'm Emily from the park. How are you?"}
    assert messages[2]["content"].startswith("I'm fine, thank you.")


async def test_no_line_while_candidate_is_still_answering(make, interviewer):
    harness = make()
    await harness.session.start(None, "dual", interviewer_id=interviewer.id)
    await _settle()
    harness.llm.answer_done_verdict = False
    _, system = harness.factory.streams

    system.emit("Well, I am from Izmir and")
    await _settle()

    assert len(harness.lines()) == 1


async def test_candidate_speaking_again_cancels_the_wait(make, interviewer):
    harness = make()
    await harness.session.start(None, "dual", interviewer_id=interviewer.id)
    await _settle()
    _, system = harness.factory.streams

    system.emit("I study computer engineering.")
    system.emit("and I", is_final=False)
    await asyncio.sleep(PAUSE_SECONDS / 2)
    await _settle()

    assert harness.llm.answer_done_calls == []


async def test_user_speech_does_not_trigger_a_line(make, interviewer):
    harness = make()
    await harness.session.start(None, "dual", interviewer_id=interviewer.id)
    await _settle()
    mic, _ = harness.factory.streams

    mic.emit("Hi, I'm Emily.")
    await _settle()

    assert len(harness.lines()) == 1
    assert harness.of_type("translation") == []


async def test_generate_answer_writes_next_line_at_once(make, interviewer):
    harness = make()
    await harness.session.start(None, "dual", interviewer_id=interviewer.id)
    await _settle()

    await harness.session.generate_answer()
    await _settle()

    assert harness.lines()[-1] == "Great! Tell me about yourself."
    assert harness.llm.answer_done_calls == []


async def test_closing_line_hides_marker_and_marks_interview_over(make, interviewer):
    harness = make(turns=(GOODBYE,))

    await harness.session.start(None, "dual", interviewer_id=interviewer.id)
    await _settle()

    assert harness.lines() == ["Thanks, bye! "]
    assert harness.of_type("answer_done")[0]["is_final"] is True


async def test_written_line_is_not_added_to_history(make, interviewer):
    harness = make()
    await harness.session.start(None, "dual", interviewer_id=interviewer.id)
    await _settle()

    await harness.session.generate_answer()
    await _settle()

    _, messages, _ = harness.llm.interviewer_calls[1]
    assert len(messages) == 1


async def test_line_error_is_reported_on_the_card(make, interviewer):
    harness = make()
    harness.llm.fail = True

    await harness.session.start(None, "dual", interviewer_id=interviewer.id)
    await _settle()

    assert harness.of_type("answer_error")[0]["message"] == "proxy kapalı"


async def test_single_source_treats_first_speaker_as_user(make, interviewer):
    harness = make()
    await harness.session.start(None, "mic", interviewer_id=interviewer.id)
    await _settle()
    (stream,) = harness.factory.streams

    stream.emit("Hi, I'm Emily.", speaker=0)
    stream.emit("Hello, I'm Alex.", speaker=1)
    await _settle()

    roles = {m["text"]: m["role"] for m in harness.of_type("transcript")}
    assert roles == {"Hi, I'm Emily.": "me", "Hello, I'm Alex.": "them"}


async def test_system_only_mode_treats_all_speech_as_candidate(make, interviewer):
    harness = make()
    await harness.session.start(None, "system", interviewer_id=interviewer.id)
    await _settle()
    (stream,) = harness.factory.streams

    stream.emit("Hello, I'm Alex.", speaker=0)
    await _settle()

    assert harness.of_type("transcript")[0]["role"] == "them"


async def test_failed_candidate_start_leaves_interviewer_role(make, interviewer, profile):
    harness = make()
    await harness.session.start(None, "dual", interviewer_id=interviewer.id)
    await _settle()

    await harness.session.start(999, "dual")
    await harness.session.generate_answer()
    await _settle()

    assert len(harness.llm.interviewer_calls) == 1


async def test_turning_auto_answer_off_keeps_the_line_wait(make, interviewer):
    harness = make()
    await harness.session.start(None, "dual", interviewer_id=interviewer.id)
    await _settle()
    _, system = harness.factory.streams

    system.emit("I'm fine, thank you.")
    harness.session.set_auto_answer(False)
    await _settle()

    assert harness.lines()[-1] == "Great! Tell me about yourself."


async def test_profile_cannot_change_in_interviewer_role(make, interviewer, profile):
    harness = make()
    await harness.session.start(None, "dual", interviewer_id=interviewer.id)

    await harness.session.set_profile(profile.id)

    assert harness.of_type("profile_changed") == []
    assert "değiştirilemez" in harness.of_type("error")[0]["message"]
