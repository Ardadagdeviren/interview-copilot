"""Deneme mülakatçısının sözlerinin Copilot'a doğrudan aktarılması."""

import asyncio

import pytest

from app.copilot.session import CopilotSession
from app.interviewers.feed import InterviewerFeed
from tests.fakes import FakeLlm, FakeSttFactory
from tests.test_practice_session import Harness as PracticeHarness

SETTLE_SECONDS = 0.05


async def _settle() -> None:
    await asyncio.sleep(SETTLE_SECONDS)


class Copilot:
    def __init__(self, repo, user_settings, feed: InterviewerFeed):
        self.sent: list[dict] = []
        self.factory = FakeSttFactory()
        self.llm = FakeLlm()
        self.session = CopilotSession(
            self._send,
            self.factory,
            self.llm,
            repo,
            user_settings,
            question_pause_seconds=0.01,
            feed=feed,
        )

    async def _send(self, message: dict) -> None:
        self.sent.append(message)

    def of_type(self, message_type: str) -> list[dict]:
        return [m for m in self.sent if m["type"] == message_type]

    def roles(self) -> list[tuple[str, str]]:
        return [(m["role"], m["text"]) for m in self.of_type("transcript") if m["is_final"]]


@pytest.fixture
def feed() -> InterviewerFeed:
    return InterviewerFeed()


@pytest.fixture
def copilot(repo, user_settings, feed) -> Copilot:
    return Copilot(repo, user_settings, feed)


async def test_fed_sentence_is_handled_like_heard_interviewer_speech(copilot, feed, profile):
    await copilot.session.start(profile.id, "system")

    await feed.publish("Tell me about yourself?")
    await _settle()

    transcript = copilot.of_type("transcript")[0]
    assert transcript | {"source": "system", "role": "them", "is_final": True} == transcript
    assert copilot.of_type("translation")[0]["text"] == "TR:Tell me about yourself?"


async def test_fed_question_triggers_auto_answer(copilot, feed, profile):
    await copilot.session.start(profile.id, "system", auto_answer=True)

    await feed.publish("Why do you want this job?")
    await _settle()

    assert copilot.of_type("answer_done")
    assert copilot.llm.answer_calls[0][1][-1] == ("them", "Why do you want this job?")


async def test_copilot_ignores_feed_before_start_and_after_stop(copilot, feed, profile):
    await feed.publish("Too early")
    await copilot.session.start(profile.id, "system")
    await copilot.session.stop()

    await feed.publish("Too late")
    await _settle()

    assert copilot.of_type("transcript") == []


async def test_during_practice_heard_interviewer_audio_is_dropped(copilot, feed, profile):
    await copilot.session.start(profile.id, "dual")
    feed.practice_started()
    mic, system = copilot.factory.streams

    system.emit("Tell me about yourself")
    feed.set_speaking(True)
    mic.emit("Tell me about yourself")
    await _settle()
    feed.set_speaking(False)
    mic.emit("I am a backend developer")
    await _settle()

    assert copilot.roles() == [("me", "I am a backend developer")]
    assert copilot.llm.translate_calls == []


async def test_during_practice_single_source_speech_is_the_candidate(copilot, feed, profile):
    await copilot.session.start(profile.id, "mic")
    feed.practice_started()
    await feed.publish("How are you?")

    copilot.factory.streams[0].emit("I'm good", speaker=0)
    copilot.factory.streams[0].emit("Thanks", speaker=1)
    await _settle()

    assert copilot.roles() == [("them", "How are you?"), ("me", "I'm good"), ("me", "Thanks")]


async def test_without_practice_roles_are_unchanged(copilot, feed, profile):
    await copilot.session.start(profile.id, "mic")
    feed.practice_started()
    feed.practice_finished()

    copilot.factory.streams[0].emit("Question", speaker=1)
    copilot.factory.streams[0].emit("Answer", speaker=0)
    await _settle()

    assert copilot.roles() == [("them", "Question"), ("me", "Answer")]


async def test_listener_errors_do_not_break_publishing(feed):
    received: list[str] = []

    async def broken(_: str) -> None:
        raise RuntimeError("boom")

    async def working(text: str) -> None:
        received.append(text)

    feed.subscribe(broken)
    feed.subscribe(working)
    await feed.publish("Hello")

    assert received == ["Hello"]


async def test_practice_publishes_spoken_sentences_and_speaking_state(
    settings, repo, user_settings, feed
):
    practice = PracticeHarness(settings, repo, user_settings)
    practice.session._feed = feed
    received: list[tuple[str, bool]] = []

    async def listener(text: str) -> None:
        received.append((text, feed.is_speaking))

    feed.subscribe(listener)
    await practice.session.start(practice.create_interviewer(), None)
    await _settle()

    assert received == [
        ("Hi, I'm Sarah from Acme.", True),
        ("How are you doing today?", True),
    ]
    assert feed.is_active
    assert not feed.is_speaking

    await practice.session.stop()

    assert not feed.is_active


async def test_ended_practice_releases_the_feed(settings, repo, user_settings, feed):
    from tests.fakes import FakeInterviewerLlm
    from tests.test_practice_session import CLOSING_TURN

    practice = PracticeHarness(
        settings, repo, user_settings, llm=FakeInterviewerLlm(turns=(CLOSING_TURN,))
    )
    practice.session._feed = feed

    await practice.session.start(practice.create_interviewer(), None)
    await _settle()

    assert practice.session.phase == "ended"
    assert not feed.is_active


async def test_unexpected_turn_error_releases_speaking_and_hands_turn_to_candidate(
    settings, repo, user_settings, feed
):
    from tests.fakes import FakeInterviewerLlm

    class BrokenLlm(FakeInterviewerLlm):
        async def stream_interviewer_turn(self, system, messages, model):
            self.interviewer_calls.append((system, messages, model))
            raise RuntimeError("beklenmeyen")
            yield ""  # pragma: no cover - async generator yapmak için

    practice = PracticeHarness(settings, repo, user_settings, llm=BrokenLlm())
    practice.session._feed = feed

    await practice.session.start(practice.create_interviewer(), None)
    await _settle()

    assert feed.is_active
    assert not feed.is_speaking
    assert practice.session.phase == "candidate"
    assert "Mülakatçı konuşamadı" in practice.of_type("error")[0]["message"]
