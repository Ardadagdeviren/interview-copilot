import asyncio

import pytest

from app.copilot.session import CopilotSession
from tests.fakes import FakeLlm, FakeSttFactory

SETTLE_SECONDS = 0.05
QUESTION_PAUSE_SECONDS = 0.01


async def _settle() -> None:
    """Arka plan görevlerinin (ayar okuma dahil) bitmesini bekler."""
    await asyncio.sleep(SETTLE_SECONDS)


class Harness:
    def __init__(self, repo, user_settings, factory=None, llm=None):
        self.sent: list[dict] = []
        self.factory = factory or FakeSttFactory()
        self.llm = llm or FakeLlm()
        self.user_settings = user_settings
        self.session = CopilotSession(
            self._send,
            self.factory,
            self.llm,
            repo,
            user_settings,
            question_pause_seconds=QUESTION_PAUSE_SECONDS,
        )

    async def _send(self, message: dict) -> None:
        self.sent.append(message)

    def of_type(self, message_type: str) -> list[dict]:
        return [message for message in self.sent if message["type"] == message_type]


@pytest.fixture
async def harness(repo, user_settings):
    instance = Harness(repo, user_settings)
    yield instance
    await instance.session.stop(notify=False)


async def test_dual_mode_opens_both_sources_without_diarization(harness, profile):
    await harness.session.start(profile.id, "dual")

    assert harness.factory.diarize_flags == [False, False]
    statuses = [(m["source"], m["status"]) for m in harness.of_type("source_status")]
    assert statuses == [("mic", "listening"), ("system", "listening")]
    assert harness.of_type("started")[0]["profile"] == {"id": profile.id, "name": profile.name}


async def test_single_mode_requests_diarization(harness, profile):
    await harness.session.start(profile.id, "system")

    assert harness.factory.diarize_flags == [True]


async def test_start_with_unknown_profile_reports_error(harness):
    await harness.session.start(999, "dual")

    assert harness.of_type("error")[0]["message"] == "Seçilen profil bulunamadı"
    assert harness.factory.streams == []


async def test_dual_mode_translates_only_interviewer_speech(harness, profile):
    await harness.session.start(profile.id, "dual")
    mic, system = harness.factory.streams

    mic.emit("I am fine")
    system.emit("Tell me about yourself")
    await _settle()

    roles = {m["text"]: m["role"] for m in harness.of_type("transcript")}
    assert roles == {"I am fine": "me", "Tell me about yourself": "them"}
    assert [m["text"] for m in harness.of_type("translation")] == ["TR:Tell me about yourself"]


async def test_interim_and_final_share_id_then_next_utterance_gets_new_id(harness, profile):
    await harness.session.start(profile.id, "system")
    stream = harness.factory.streams[0]

    stream.emit("Tell", is_final=False)
    stream.emit("Tell me", is_final=True)
    stream.emit("More", is_final=True)
    await _settle()

    ids = [m["id"] for m in harness.of_type("transcript")]
    assert ids[0] == ids[1] != ids[2]
    # Çeviriler arka planda paralel çalışır; hangisinin önce çağrılacağı belli değildir.
    assert sorted(harness.llm.translate_calls) == [("More", ("Tell me",)), ("Tell me", ())]


async def test_single_mode_first_speaker_is_interviewer(harness, profile):
    await harness.session.start(profile.id, "mic")
    stream = harness.factory.streams[0]

    stream.emit("Question", speaker=1)
    stream.emit("Answer", speaker=0)
    await _settle()

    assert [m["role"] for m in harness.of_type("transcript")] == ["them", "me"]


async def test_single_mode_without_diarization_treats_all_as_interviewer(harness, profile):
    await harness.session.start(profile.id, "mic")
    stream = harness.factory.streams[0]

    stream.emit("One")
    stream.emit("Two")
    await _settle()

    assert [m["role"] for m in harness.of_type("transcript")] == ["them", "them"]


async def test_session_continues_when_one_source_drops(harness, profile):
    await harness.session.start(profile.id, "dual")
    mic, system = harness.factory.streams

    mic.fail()
    await _settle()
    system.emit("Still here?")
    await _settle()

    lost = [m for m in harness.of_type("source_status") if m["status"] == "lost"]
    assert [m["source"] for m in lost] == ["mic"]
    assert mic.closed is True
    assert harness.of_type("error") == []
    assert harness.of_type("transcript")[0]["text"] == "Still here?"


async def test_reports_error_when_all_sources_drop(harness, profile):
    await harness.session.start(profile.id, "dual")

    await harness.session.handle_source_lost("mic")
    await harness.session.handle_source_lost("system")
    await harness.session.handle_source_lost("system")

    assert len([m for m in harness.of_type("source_status") if m["status"] == "lost"]) == 2
    assert "Tüm ses kaynakları koptu" in harness.of_type("error")[0]["message"]


async def test_starts_with_remaining_source_when_one_fails_to_connect(repo, user_settings, profile):
    harness = Harness(repo, user_settings, factory=FakeSttFactory(fail_calls=(0,)))

    await harness.session.start(profile.id, "dual")

    statuses = [(m["source"], m["status"]) for m in harness.of_type("source_status")]
    assert statuses == [("mic", "lost"), ("system", "listening")]
    assert len(harness.of_type("started")) == 1
    await harness.session.stop(notify=False)


async def test_start_fails_when_no_source_connects(repo, user_settings, profile):
    harness = Harness(repo, user_settings, factory=FakeSttFactory(fail_calls=(0, 1)))

    await harness.session.start(profile.id, "dual")

    assert harness.of_type("started") == []
    assert [m["message"] for m in harness.of_type("error")] == [
        "Yazıya dökme başlatılamadı: Deepgram bağlantısı kurulamadı"
    ]


async def test_audio_is_routed_to_matching_source(harness, profile):
    await harness.session.start(profile.id, "dual")
    mic, system = harness.factory.streams

    await harness.session.handle_audio("system", b"\x01\x02")

    assert (mic.audio, system.audio) == ([], [b"\x01\x02"])


async def test_send_failure_marks_source_lost(harness, profile):
    await harness.session.start(profile.id, "dual")
    harness.factory.streams[0].fail_on_send = True

    await harness.session.handle_audio("mic", b"\x00")

    assert [m["source"] for m in harness.of_type("source_status") if m["status"] == "lost"] == ["mic"]


async def test_generate_answer_streams_deltas_with_history(harness, profile):
    await harness.session.start(profile.id, "dual")
    harness.factory.streams[1].emit("Why should we hire you?")
    await _settle()

    await harness.session.generate_answer()
    await _settle()

    assert "".join(m["text"] for m in harness.of_type("answer_delta")) == "Full answer."
    assert len(harness.of_type("answer_start")) == len(harness.of_type("answer_done")) == 1
    assert harness.llm.answer_calls == [(profile.name, (("them", "Why should we hire you?"),))]


async def test_generate_answer_without_conversation_reports_error(harness, profile):
    await harness.session.start(profile.id, "dual")

    await harness.session.generate_answer()

    assert "Henüz konuşma yok" in harness.of_type("error")[0]["message"]


async def test_generate_answer_before_start_reports_error(harness):
    await harness.session.generate_answer()

    assert "profil" in harness.of_type("error")[0]["message"]


async def test_llm_failures_are_reported_not_raised(harness, profile):
    await harness.session.start(profile.id, "dual")
    harness.llm.fail = True
    harness.factory.streams[1].emit("Question?")
    await _settle()

    await harness.session.generate_answer()
    await _settle()

    assert "Çeviri yapılamadı" in harness.of_type("error")[0]["message"]
    assert harness.of_type("answer_error")[0]["message"] == "proxy kapalı"
    assert harness.of_type("answer_done") == []


async def test_set_profile_changes_profile_used_for_answers(harness, profile, repo):
    from app.profiles.models import ProfileInput

    other = repo.create(ProfileInput(name="Data Analyst - Y"))
    await harness.session.start(profile.id, "dual")
    harness.factory.streams[1].emit("Question?")
    await _settle()

    await harness.session.set_profile(other.id)
    await harness.session.set_profile(999)
    await harness.session.generate_answer()
    await _settle()

    assert harness.of_type("profile_changed")[0]["profile"]["name"] == "Data Analyst - Y"
    assert harness.llm.answer_calls[0][0] == "Data Analyst - Y"
    assert harness.of_type("error")[0]["message"] == "Seçilen profil bulunamadı"


async def test_stop_closes_streams_and_notifies(harness, profile):
    await harness.session.start(profile.id, "dual")

    await harness.session.stop()

    assert all(stream.closed for stream in harness.factory.streams)
    assert harness.sent[-1] == {"type": "stopped"}


async def test_answer_uses_current_settings_even_when_changed_mid_interview(harness, profile):
    from app.settings.models import UserSettings

    await harness.session.start(profile.id, "dual")
    harness.factory.streams[1].emit("Question?")
    await _settle()

    await harness.session.generate_answer()
    await _settle()
    harness.user_settings.update(
        UserSettings(
            answer_model="claude-sonnet-5-5", translate_model="claude-haiku-5-5", answer_level="easy"
        )
    )
    await harness.session.generate_answer()
    await _settle()

    assert harness.llm.answer_options == [
        ("claude-opus-5-5", "medium"),
        ("claude-sonnet-5-5", "easy"),
    ]
    assert harness.llm.translate_models == ["claude-haiku-5-5"]


async def test_next_answer_sees_previous_suggested_answer(harness, profile):
    await harness.session.start(profile.id, "dual")
    harness.factory.streams[1].emit("Tell me about yourself.")
    await _settle()
    await harness.session.generate_answer()
    await _settle()

    harness.factory.streams[1].emit("Why this job?")
    await _settle()
    await harness.session.generate_answer()
    await _settle()

    assert harness.llm.answer_calls[1][1] == (
        ("them", "Tell me about yourself."),
        ("suggested", "Full answer."),
        ("them", "Why this job?"),
    )


async def test_failed_answer_is_not_kept_as_suggestion(harness, profile):
    await harness.session.start(profile.id, "dual")
    harness.factory.streams[1].emit("Question?")
    await _settle()
    harness.llm.fail = True
    await harness.session.generate_answer()
    await _settle()

    harness.llm.fail = False
    await harness.session.generate_answer()
    await _settle()

    assert harness.llm.answer_calls[1][1] == (("them", "Question?"),)


# --- hibrit mod (otomatik cevap) ---


async def _hear(harness, text: str, is_final: bool = True) -> None:
    harness.factory.streams[1].emit(text, is_final=is_final)
    await _settle()


async def test_auto_answer_off_waits_for_manual_trigger(harness, profile):
    await harness.session.start(profile.id, "dual")

    await _hear(harness, "Why should we hire you?")

    assert harness.llm.answer_calls == []


async def test_auto_answer_answers_question_after_interviewer_pauses(harness, profile):
    await harness.session.start(profile.id, "dual", auto_answer=True)

    await _hear(harness, "Why should we hire you?")

    assert harness.llm.answer_calls == [(profile.name, (("them", "Why should we hire you?"),))]
    assert harness.llm.question_calls == []


async def test_auto_answer_asks_model_when_there_is_no_question_mark(harness, profile):
    await harness.session.start(profile.id, "dual", auto_answer=True)

    await _hear(harness, "Tell me about yourself.")

    assert harness.llm.question_calls == ["Tell me about yourself."]
    assert len(harness.llm.answer_calls) == 1


async def test_auto_answer_starts_answer_while_question_check_runs(harness, profile):
    await harness.session.start(profile.id, "dual", auto_answer=True)
    harness.llm.question_gate = asyncio.Event()

    await _hear(harness, "Tell me about yourself.")

    assert harness.llm.question_calls == ["Tell me about yourself."]
    assert len(harness.llm.answer_calls) == 1
    assert harness.of_type("answer_start") == []

    harness.llm.question_gate.set()
    await _settle()

    assert len(harness.of_type("answer_start")) == 1
    assert "".join(m["text"] for m in harness.of_type("answer_delta")) == "Full answer."
    assert len(harness.of_type("answer_done")) == 1


async def test_auto_answer_drops_parallel_answer_for_statements(harness, profile):
    await harness.session.start(profile.id, "dual", auto_answer=True)
    harness.llm.question_verdict = False

    await _hear(harness, "Thanks, that was helpful.")
    await harness.session.generate_answer()
    await _settle()

    assert len(harness.of_type("answer_start")) == 1
    assert all(role != "suggested" for role, _ in harness.llm.answer_calls[-1][1])


async def test_auto_answer_cancels_parallel_answer_when_interviewer_continues(
    harness, profile
):
    await harness.session.start(profile.id, "dual", auto_answer=True)
    harness.llm.question_gate = asyncio.Event()
    await _hear(harness, "So, about your last job.")

    await _hear(harness, "And", is_final=False)
    harness.llm.question_gate.set()
    await _settle()

    assert harness.of_type("answer_start") == []


async def test_auto_answer_skips_statements(harness, profile):
    await harness.session.start(profile.id, "dual", auto_answer=True)
    harness.llm.question_verdict = False

    await _hear(harness, "Thanks, that was helpful.")

    assert harness.llm.answer_calls == []


async def test_auto_answer_joins_interviewer_turn_split_by_short_pauses(harness, profile):
    await harness.session.start(profile.id, "dual", auto_answer=True)
    harness.factory.streams[1].emit("So, about your last job.")
    harness.factory.streams[1].emit("Why did you leave?")
    await _settle()

    assert harness.llm.question_calls == []
    assert len(harness.llm.answer_calls) == 1
    assert harness.llm.answer_calls[0][1] == (
        ("them", "So, about your last job."),
        ("them", "Why did you leave?"),
    )


async def test_auto_answer_does_not_repeat_after_manual_answer(harness, profile):
    await harness.session.start(profile.id, "dual", auto_answer=True)
    harness.factory.streams[1].emit("Why us?")
    for _ in range(100):
        if harness.of_type("transcript"):
            break
        await asyncio.sleep(0)
    await harness.session.generate_answer()
    await _settle()

    assert len(harness.llm.answer_calls) == 1


async def test_auto_answer_ignores_candidate_speech(harness, profile):
    await harness.session.start(profile.id, "dual", auto_answer=True)

    harness.factory.streams[0].emit("Is that okay?")
    await _settle()

    assert harness.llm.answer_calls == []


async def test_auto_answer_can_be_toggled_mid_interview(harness, profile):
    await harness.session.start(profile.id, "dual")
    harness.session.set_auto_answer(True)
    await _hear(harness, "First question?")

    harness.session.set_auto_answer(False)
    await _hear(harness, "Second question?")

    assert len(harness.llm.answer_calls) == 1


async def test_auto_answer_reports_detection_failure(harness, profile):
    await harness.session.start(profile.id, "dual", auto_answer=True)
    harness.llm.fail = True

    await _hear(harness, "Tell me about yourself.")

    assert "Soru algılanamadı" in harness.of_type("error")[-1]["message"]


# --- doğal konuşma modu ---


async def test_natural_speech_is_off_by_default(harness, profile):
    await harness.session.start(profile.id, "dual")
    await _hear(harness, "Why us?")

    await harness.session.generate_answer()
    await _settle()

    assert harness.llm.natural_speech_flags == [None]


async def test_natural_speech_flag_from_start_and_toggle_reaches_answers(harness, profile):
    await harness.session.start(profile.id, "dual", natural_speech=True)
    await _hear(harness, "Why us?")
    await harness.session.generate_answer()
    await _settle()

    harness.session.set_natural_speech(False)
    await harness.session.generate_answer()
    await _settle()

    assert harness.llm.natural_speech_flags == ["medium", None]


async def test_natural_speech_uses_level_from_settings(harness, profile):
    from app.settings.models import UserSettings

    harness.user_settings.update(
        UserSettings(
            answer_model="claude-opus-5-5",
            translate_model="claude-haiku-5-5",
            natural_speech_level="heavy",
        )
    )
    await harness.session.start(profile.id, "dual", natural_speech=True)
    await _hear(harness, "Why us?")

    await harness.session.generate_answer()
    await _settle()

    assert harness.llm.natural_speech_flags == ["heavy"]


async def test_light_natural_speech_alternates_self_corrections(harness, profile):
    from app.settings.models import UserSettings

    harness.user_settings.update(
        UserSettings(
            answer_model="claude-opus-5-5",
            translate_model="claude-haiku-5-5",
            natural_speech_level="light",
        )
    )
    await harness.session.start(profile.id, "dual", natural_speech=True)
    await _hear(harness, "Why us?")

    for _ in range(3):
        await harness.session.generate_answer()
        await _settle()

    assert harness.llm.natural_speech_flags == [
        "light_with_correction",
        "light",
        "light_with_correction",
    ]


async def test_stopping_mid_answer_closes_the_llm_stream_right_away(repo, user_settings, profile):
    stream_closed = asyncio.Event()

    class ClosingLlm(FakeLlm):
        async def stream_answer(self, profile, history, model, level, natural_speech=None):
            try:
                yield "Partial "
                yield "answer."
            finally:
                stream_closed.set()

    delta_gate = asyncio.Event()
    harness = Harness(repo, user_settings, llm=ClosingLlm())
    original_send = harness._send

    async def blocking_send(message: dict) -> None:
        await original_send(message)
        if message["type"] == "answer_delta":
            await delta_gate.wait()

    harness.session._send = blocking_send
    await harness.session.start(profile.id, "dual")
    harness.factory.streams[1].emit("Tell me about yourself?")
    await _settle()
    await harness.session.generate_answer()
    await _settle()
    assert harness.of_type("answer_delta"), "cevap akışı başlamalıydı"

    await harness.session.stop(notify=False)

    assert stream_closed.is_set()


async def test_overlapping_interviewer_sentences_leave_a_single_question_wait(
    repo, user_settings, profile
):
    harness = Harness(repo, user_settings)
    first_send_gate = asyncio.Event()
    original_send = harness._send
    blocked: list[str] = []

    async def send(message: dict) -> None:
        await original_send(message)
        if message["type"] == "transcript" and message["text"] == "So, about your job." and not blocked:
            blocked.append(message["text"])
            await first_send_gate.wait()

    harness.session._send = send
    await harness.session.start(profile.id, "dual", auto_answer=True)
    harness.llm.question_gate = asyncio.Event()

    first = asyncio.create_task(harness.session.handle_fed_interviewer("So, about your job."))
    await asyncio.sleep(0)
    await harness.session.handle_fed_interviewer("What did you build there.")
    first_send_gate.set()
    await first
    await _settle()

    try:
        assert len(harness.llm.question_calls) == 1
    finally:
        harness.llm.question_gate.set()
        await harness.session.stop(notify=False)


async def test_unexpected_question_check_error_cancels_the_parallel_answer(harness, profile):
    answer_cancelled = asyncio.Event()

    async def broken_check(text: str, model: str) -> bool:
        await asyncio.sleep(0.01)
        raise RuntimeError("beklenmeyen")

    async def slow_answer(profile, history, model, level, natural_speech=None):
        try:
            await asyncio.sleep(10)
            yield "never"
        finally:
            answer_cancelled.set()

    harness.llm.is_question = broken_check
    harness.llm.stream_answer = slow_answer
    await harness.session.start(profile.id, "dual", auto_answer=True)

    await _hear(harness, "Tell me about yourself.")
    await _settle()

    assert answer_cancelled.is_set()
    assert "Soru algılanamadı" in harness.of_type("error")[-1]["message"]
