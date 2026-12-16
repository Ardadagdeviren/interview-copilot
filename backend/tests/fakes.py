"""Testler için sahte STT ve LLM."""

import asyncio
from collections.abc import AsyncIterator

from app.llm.service import LlmError
from app.llm.tagging import FALLBACK_TAG, Tag
from app.stt.base import SttError, TranscriptEvent

_END = object()


class FakeSttStream:
    def __init__(self) -> None:
        self.audio: list[bytes] = []
        self.closed = False
        self.fail_on_send = False
        self._queue: asyncio.Queue[object] = asyncio.Queue()

    def emit(self, text: str, is_final: bool = True, speaker: int | None = None) -> None:
        self._queue.put_nowait(TranscriptEvent(text, is_final, speaker))

    def fail(self) -> None:
        self._queue.put_nowait(SttError("Deepgram bağlantısı koptu"))

    async def send_audio(self, pcm: bytes) -> None:
        if self.fail_on_send:
            raise SttError("Deepgram bağlantısı koptu")
        self.audio.append(pcm)

    async def events(self) -> AsyncIterator[TranscriptEvent]:
        while True:
            item = await self._queue.get()
            if item is _END:
                return
            if isinstance(item, Exception):
                raise item
            yield item

    async def close(self) -> None:
        self.closed = True
        self._queue.put_nowait(_END)


class FakeSttFactory:
    def __init__(self, fail_calls: tuple[int, ...] = ()) -> None:
        self.streams: list[FakeSttStream] = []
        self.diarize_flags: list[bool] = []
        self._fail_calls = fail_calls

    async def __call__(self, diarize: bool) -> FakeSttStream:
        call_index = len(self.diarize_flags)
        self.diarize_flags.append(diarize)
        if call_index in self._fail_calls:
            raise SttError("Deepgram bağlantısı kurulamadı")
        stream = FakeSttStream()
        self.streams.append(stream)
        return stream


class FakeLlm:
    def __init__(self, answer_chunks: tuple[str, ...] = ("Full ", "answer.")) -> None:
        self.answer_chunks = answer_chunks
        self.fail = False
        self.models = ["claude-haiku-5-5", "claude-opus-5-5"]
        self.translate_calls: list[tuple[str, tuple[str, ...]]] = []
        self.translate_models: list[str] = []
        self.answer_calls: list[tuple[str, tuple[tuple[str, str], ...]]] = []
        self.answer_options: list[tuple[str, str]] = []
        self.natural_speech_flags: list[str | None] = []
        self.question_verdict = True
        self.question_calls: list[str] = []
        # Ayarlanırsa soru kararı bu olay tetiklenene kadar bekletilir.
        self.question_gate: asyncio.Event | None = None
        # Ortak mülakat etiketleri: metne göre etiket; bulunmazsa varsayılan.
        self.tags: dict[str, Tag] = {}
        self.tag_calls: list[tuple[str, str, tuple[tuple[str, str], ...], str]] = []
        self.tag_fail = False
        # Ayarlanırsa etiket bu olay tetiklenene kadar bekletilir.
        self.tag_gate: asyncio.Event | None = None

    async def list_models(self) -> list[str]:
        return self.models

    async def translate(self, text: str, context: tuple[str, ...], model: str) -> str:
        self.translate_calls.append((text, context))
        self.translate_models.append(model)
        if self.fail:
            raise LlmError("proxy kapalı")
        return f"TR:{text}"

    async def is_question(self, text: str, model: str) -> bool:
        self.question_calls.append(text)
        if self.question_gate is not None:
            await self.question_gate.wait()
        if self.fail:
            raise LlmError("proxy kapalı")
        return self.question_verdict

    async def tag_utterance(self, me, partner, recent, text: str, model: str) -> Tag:
        self.tag_calls.append((me.name, partner.name, recent, text))
        if self.tag_gate is not None:
            await self.tag_gate.wait()
        if self.tag_fail:
            raise LlmError("proxy kapalı")
        return self.tags.get(text, FALLBACK_TAG)

    async def stream_answer(
        self, profile, history, model, level, natural_speech: str | None = None
    ) -> AsyncIterator[str]:
        self.answer_calls.append((profile.name, history))
        self.natural_speech_flags.append(natural_speech)
        self.answer_options.append((model, level))
        if self.fail:
            raise LlmError("proxy kapalı")
        for chunk in self.answer_chunks:
            yield chunk


FEEDBACK_JSON = (
    '{"overall_score": 6, "hire_decision": "maybe", "hire_reason": "Tarihler net değil.",'
    ' "summary": "Fena değil.", "strengths": ["Net"],'
    ' "improvements": ["Örnek ver"], "answers": [{"question": "How are you?",'
    ' "answer": "Fine.", "comment": "Kısa.", "better_answer": "I am doing well."}]}'
)

DEFAULT_INTERVIEWER_TURN = ("Hi, I'm Sarah from Acme. ", "How are you doing today?")


class FakeInterviewerLlm(FakeLlm):
    """Mülakatçı turlarını sırayla döndürür; liste biterse son tur tekrarlanır."""

    def __init__(self, turns: tuple[tuple[str, ...], ...] = (DEFAULT_INTERVIEWER_TURN,)) -> None:
        super().__init__()
        self.turns = turns
        self.interviewer_calls: list[tuple[list, list, str]] = []
        self.answer_done_verdict = True
        self.answer_done_fail = False
        self.answer_done_calls: list[tuple[str, str, str]] = []
        self.feedback_text = FEEDBACK_JSON
        self.feedback_calls: list[tuple[str, str]] = []

    async def write_feedback(self, message: str, model: str) -> str:
        self.feedback_calls.append((message, model))
        if self.fail:
            raise LlmError("proxy kapalı")
        return self.feedback_text

    async def is_answer_complete(self, question: str, answer: str, model: str) -> bool:
        self.answer_done_calls.append((question, answer, model))
        if self.answer_done_fail:
            raise LlmError("proxy kapalı")
        return self.answer_done_verdict

    async def stream_interviewer_turn(self, system, messages, model) -> AsyncIterator[str]:
        index = len(self.interviewer_calls)
        self.interviewer_calls.append((system, messages, model))
        if self.fail:
            raise LlmError("proxy kapalı")
        for chunk in self.turns[min(index, len(self.turns) - 1)]:
            yield chunk


class FakeTts:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []
        self.fail = False

    async def synthesize(self, text: str, voice: str) -> bytes:
        self.calls.append((text, voice))
        if self.fail:
            from app.tts.base import TtsError

            raise TtsError("Deepgram seslendirme hatası (HTTP 500)")
        return text.encode()


class FakePlayer:
    def __init__(self) -> None:
        self.played: list[bytes] = []
        # Ayarlanırsa çalma bu olay tetiklenene kadar sürer.
        self.gate: asyncio.Event | None = None

    async def play(self, audio: bytes) -> None:
        self.played.append(audio)
        if self.gate is not None:
            await self.gate.wait()
