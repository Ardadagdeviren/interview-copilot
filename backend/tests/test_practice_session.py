import asyncio

import pytest

from app.interviewers.models import InterviewerInput
from app.interviewers.repository import InterviewerRepository
from app.practice.session import PracticeSession
from tests.fakes import FakeInterviewerLlm, FakePlayer, FakeSttFactory, FakeTts

SETTLE_SECONDS = 0.05
ANSWER_PAUSE_SECONDS = 0.02
CHECK_PAUSE_SECONDS = 0.01
THINKING_PAUSE_SECONDS = 0.3

CLOSING_TURN = ("It was great talking to you. ", "We'll be in touch. Goodbye! ", "[END]")


async def _settle() -> None:
    await asyncio.sleep(SETTLE_SECONDS)


class Harness:
    def __init__(self, settings, repo, user_settings, llm=None, echo_tail_seconds=0.0):
        self.sent: list[dict] = []
        self.factory = FakeSttFactory()
        self.llm = llm or FakeInterviewerLlm()
        self.tts = FakeTts()
        self.player = FakePlayer()
        self.interviewers = InterviewerRepository(settings.db_path)
        self.session = PracticeSession(
            self._send,
            self.factory,
            self.llm,
            self.tts,
            self.player,
            self.interviewers,
            repo,
            user_settings,
            answer_pause_seconds=ANSWER_PAUSE_SECONDS,
            check_pause_seconds=CHECK_PAUSE_SECONDS,
            thinking_pause_seconds=THINKING_PAUSE_SECONDS,
            echo_tail_seconds=echo_tail_seconds,
        )

    async def _send(self, message: dict) -> None:
        self.sent.append(message)

    def of_type(self, message_type: str) -> list[dict]:
        return [message for message in self.sent if message["type"] == message_type]

    def lines(self, role: str, is_final: bool = True) -> list[str]:
        return [
            m["text"]
            for m in self.of_type("practice_line")
            if m["role"] == role and m["is_final"] is is_final
        ]

    def create_interviewer(self, **overrides) -> int:
        data = InterviewerInput(**{"name": "Sarah", "voice": "aura-2-apollo-en", **overrides})
        return self.interviewers.create(data).id


@pytest.fixture
def harness(settings, repo, user_settings) -> Harness:
    return Harness(settings, repo, user_settings)


async def _start(harness: Harness, candidate_id: int | None = None) -> None:
    await harness.session.start(harness.create_interviewer(), candidate_id)
    await _settle()


async def test_start_speaks_opening_sentence_by_sentence_then_gives_candidate_the_turn(harness):
    await _start(harness)

    assert harness.of_type("practice_started")[0]["interviewer"]["name"] == "Sarah"
    assert harness.factory.diarize_flags == [False]
    assert harness.tts.calls == [
        ("Hi, I'm Sarah from Acme.", "aura-2-apollo-en"),
        ("How are you doing today?", "aura-2-apollo-en"),
    ]
    assert harness.player.played == [b"Hi, I'm Sarah from Acme.", b"How are you doing today?"]
    assert harness.lines("interviewer") == ["Hi, I'm Sarah from Acme. How are you doing today?"]
    assert harness.of_type("practice_state")[-1]["state"] == "candidate"
    assert harness.session.phase == "candidate"


async def test_uses_fast_model_and_candidate_cv(harness, profile):
    await _start(harness, candidate_id=profile.id)

    system, _, model = harness.llm.interviewer_calls[0]
    assert model == "claude-haiku-5-5"
    assert "5 yıl Python" in "".join(block["text"] for block in system)


async def test_ignores_microphone_while_interviewer_speaks(harness):
    harness.player.gate = asyncio.Event()
    await _start(harness)
    stream = harness.factory.streams[0]

    stream.emit("I can hear the speaker")
    await _settle()
    harness.player.gate.set()
    await _settle()

    assert harness.lines("candidate", is_final=False) == []
    assert len(harness.llm.interviewer_calls) == 1


async def test_microphone_is_silenced_while_interviewer_speaks(harness):
    harness.player.gate = asyncio.Event()
    await harness.session.start(harness.create_interviewer(), None)
    await _settle()
    stream = harness.factory.streams[0]

    await harness.session.handle_audio(b"\x05\x06\x07")
    harness.player.gate.set()
    await _settle()
    await harness.session.handle_audio(b"\x08")

    assert stream.audio == [b"\x00\x00\x00", b"\x08"]


async def test_microphone_stays_silent_for_echo_tail_after_interviewer_stops(
    settings, repo, user_settings
):
    harness = Harness(settings, repo, user_settings, echo_tail_seconds=0.2)
    await _start(harness)
    stream = harness.factory.streams[0]

    await harness.session.handle_audio(b"\x01")
    await asyncio.sleep(0.2)
    await harness.session.handle_audio(b"\x02")

    assert harness.session.phase == "candidate"
    assert stream.audio == [b"\x00", b"\x02"]


async def test_candidate_pause_ends_answer_and_interviewer_hears_it(harness):
    await _start(harness)
    stream = harness.factory.streams[0]

    stream.emit("I'm doing", is_final=False)
    stream.emit("I'm doing well,")
    stream.emit("thanks for asking.")
    await _settle()

    assert harness.lines("candidate") == ["I'm doing well, thanks for asking."]
    _, messages, _ = harness.llm.interviewer_calls[1]
    assert messages[-1]["content"].startswith("I'm doing well, thanks for asking.")
    assert len(harness.player.played) == 4


async def test_finished_answer_hands_the_turn_back_after_a_short_check(harness):
    await _start(harness)
    stream = harness.factory.streams[0]

    stream.emit("I'm doing great, thanks.")
    await _settle()

    question, answer, model = harness.llm.answer_done_calls[0]
    assert question == "Hi, I'm Sarah from Acme. How are you doing today?"
    assert answer == "I'm doing great, thanks."
    assert model == "claude-haiku-5-5"
    assert harness.lines("candidate") == ["I'm doing great, thanks."]
    assert len(harness.llm.interviewer_calls) == 2


async def test_unfinished_answer_waits_for_the_candidate_to_go_on(harness):
    harness.llm.answer_done_verdict = False
    await _start(harness)
    stream = harness.factory.streams[0]

    stream.emit("Well, in my last job I")
    await _settle()
    assert harness.session.phase == "candidate"

    stream.emit("built the payment service.")
    await asyncio.sleep(THINKING_PAUSE_SECONDS + SETTLE_SECONDS)

    assert harness.lines("candidate") == ["Well, in my last job I built the payment service."]
    assert len(harness.llm.interviewer_calls) == 2


async def test_unfinished_answer_still_ends_after_a_long_silence(harness):
    harness.llm.answer_done_verdict = False
    await _start(harness)
    stream = harness.factory.streams[0]

    stream.emit("So I think")
    await asyncio.sleep(THINKING_PAUSE_SECONDS + SETTLE_SECONDS)

    assert harness.lines("candidate") == ["So I think"]
    assert harness.session.phase == "candidate"  # mülakatçının ikinci turu bitti, sıra yine adayda
    assert len(harness.llm.interviewer_calls) == 2


async def test_answer_check_failure_falls_back_to_the_fixed_pause(harness):
    harness.llm.answer_done_fail = True
    await _start(harness)
    stream = harness.factory.streams[0]

    stream.emit("I'm fine.")
    await _settle()

    assert harness.lines("candidate") == ["I'm fine."]
    assert harness.of_type("error") == []


async def test_done_speaking_ends_answer_immediately_with_interim_words(harness):
    harness.session._answer_pause_seconds = 60
    await _start(harness)
    stream = harness.factory.streams[0]

    stream.emit("I have five years")
    stream.emit("of Python", is_final=False)
    await _settle()
    await harness.session.done_speaking()
    await harness.session.done_speaking()
    await _settle()

    assert harness.lines("candidate") == ["I have five years of Python"]
    assert len(harness.llm.interviewer_calls) == 2


async def test_closing_turn_ends_interview_without_speaking_the_marker(settings, repo, user_settings):
    llm = FakeInterviewerLlm(turns=(CLOSING_TURN,))
    harness = Harness(settings, repo, user_settings, llm=llm)

    await _start(harness)

    assert [text for text, _ in harness.tts.calls] == [
        "It was great talking to you.",
        "We'll be in touch.",
        "Goodbye!",
    ]
    assert harness.lines("interviewer") == [
        "It was great talking to you. We'll be in touch. Goodbye!"
    ]
    assert harness.of_type("practice_ended") == [{"type": "practice_ended"}]
    assert harness.factory.streams[0].closed
    assert harness.session.phase == "ended"


async def test_llm_failure_reports_error_and_lets_candidate_retry(harness):
    harness.llm.fail = True

    await _start(harness)

    assert "Mülakatçı konuşamadı" in harness.of_type("error")[0]["message"]
    assert harness.session.phase == "candidate"


async def test_repeated_llm_failure_stops_the_interview_with_a_clear_message(harness):
    harness.llm.fail = True
    await _start(harness)
    stream = harness.factory.streams[0]

    stream.emit("Hello, can you hear me?")
    await _settle()

    errors = [m["message"] for m in harness.sent if m["type"] == "error"]
    assert "durdu" in errors[-1]
    assert harness.of_type("practice_stopped") == [{"type": "practice_stopped"}]
    assert harness.session.phase == "idle"
    assert stream.closed
    assert len(harness.llm.interviewer_calls) == 2


async def test_one_failed_turn_does_not_count_once_the_interviewer_speaks_again(harness):
    harness.llm.fail = True
    await _start(harness)
    harness.llm.fail = False
    stream = harness.factory.streams[0]

    stream.emit("Hello?")
    await _settle()
    harness.llm.fail = True
    stream.emit("I'm doing well.")
    await _settle()

    assert harness.of_type("practice_stopped") == []
    assert harness.session.phase == "candidate"


async def test_tts_failure_reports_error(harness):
    harness.tts.fail = True

    await _start(harness)

    assert "HTTP 500" in harness.of_type("error")[0]["message"]
    assert harness.player.played == []


async def test_unknown_interviewer_or_candidate_reports_error(harness):
    await harness.session.start(999, None)
    await harness.session.start(harness.create_interviewer(), 999)

    assert [m["message"] for m in harness.of_type("error")] == [
        "Seçilen mülakatçı bulunamadı",
        "Seçilen aday profili bulunamadı",
    ]
    assert harness.factory.streams == []


async def test_stt_failure_on_start_reports_error(settings, repo, user_settings):
    harness = Harness(settings, repo, user_settings)
    harness.factory = FakeSttFactory(fail_calls=(0,))
    harness.session._stt_factory = harness.factory

    await _start(harness)

    assert "Mikrofon yazıya dökülemiyor" in harness.of_type("error")[0]["message"]
    assert harness.of_type("practice_started") == []


async def test_stop_cuts_playback_and_closes_microphone(harness):
    harness.player.gate = asyncio.Event()
    await _start(harness)

    await harness.session.stop()

    assert harness.of_type("practice_stopped") == [{"type": "practice_stopped"}]
    assert harness.factory.streams[0].closed
    assert harness.session.phase == "idle"


async def test_audio_is_forwarded_and_lost_microphone_stops_practice(harness):
    await _start(harness)
    stream = harness.factory.streams[0]

    await harness.session.handle_audio(b"\x01\x02")
    stream.fail()
    await _settle()

    assert stream.audio == [b"\x01\x02"]
    assert "Mikrofon dinlenemiyor" in harness.of_type("error")[0]["message"]
    assert harness.of_type("practice_stopped")
    await harness.session.handle_audio(b"\x03")
    assert stream.audio == [b"\x01\x02"]


async def test_interview_ends_when_model_never_closes(harness):
    interviewer_id = harness.create_interviewer(question_count=3)
    await harness.session.start(interviewer_id, None)
    await _settle()

    for _ in range(20):
        if harness.session.phase == "ended":
            break
        await harness.session.done_speaking()
        await _settle()

    assert harness.session.phase == "ended"
    assert len(harness.llm.interviewer_calls) == 3 + 1 + 3 + 2


async def _answer_once(harness: Harness) -> None:
    await _start(harness)
    harness.factory.streams[0].emit("I'm doing well, thanks.")
    await _settle()
    await harness.session.stop()


async def test_feedback_is_written_from_the_interview_with_the_answer_model(harness):
    await _answer_once(harness)

    await harness.session.request_feedback()
    await _settle()

    feedback = harness.of_type("practice_feedback")[0]["feedback"]
    assert feedback["overall_score"] == 6
    assert feedback["answers"][0]["better_answer"] == "I am doing well."
    message, model = harness.llm.feedback_calls[0]
    assert "Candidate: I'm doing well, thanks." in message
    assert model == "claude-opus-5-5"


async def test_feedback_needs_at_least_one_answer(harness):
    await _start(harness)
    await harness.session.stop()

    await harness.session.request_feedback()
    await _settle()

    assert harness.llm.feedback_calls == []
    assert "en az bir cevap" in harness.of_type("practice_feedback_failed")[0]["message"]


async def test_unreadable_feedback_is_reported_as_failed(harness):
    harness.llm.feedback_text = "Sorry, no."
    await _answer_once(harness)

    await harness.session.request_feedback()
    await _settle()

    assert harness.of_type("practice_feedback") == []
    assert "hazırlanamadı" in harness.of_type("practice_feedback_failed")[0]["message"]


async def test_close_cancels_pending_feedback(harness):
    await _answer_once(harness)
    gate = asyncio.Event()
    original = harness.llm.write_feedback

    async def slow(message, model):
        await gate.wait()
        return await original(message, model)

    harness.llm.write_feedback = slow
    await harness.session.request_feedback()
    await harness.session.close()
    gate.set()
    await _settle()

    assert harness.of_type("practice_feedback") == []
