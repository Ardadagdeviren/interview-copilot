"""Sesli deneme mülakatı: mülakatçı konuşur, aday mikrofondan cevap verir.

Sıra yönetimi yarım çift yönlüdür: mülakatçı konuşurken mikrofon sesi yazıya
dökmeye sessizlik olarak gider; mülakatçı hoparlörden kendi sesini duyup adayın
söylediği sanmasın diye. Yazıya dökme gecikmeli olduğundan yalnızca metni yok
saymak yetmez: konuşmanın sonu, sıra adaya geçtikten sonra gelebilir.

Aday kısa bir süre susunca model cevabın bitip bitmediğine karar verir: bittiyse
sıra hemen mülakatçıya geçer, düşünmek için durduysa aday daha uzun beklenir.
"Bitirdim" düğmesi beklemeyi atlar.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any, Literal

from app.interviewers.feed import InterviewerFeed
from app.interviewers.models import Interviewer
from app.interviewers.prompts import (
    EXTRA_TURNS_BEFORE_CLOSING,
    TURN_CANDIDATE,
    TURN_INTERVIEWER,
    build_interviewer_messages,
    build_interviewer_system,
)
from app.interviewers.repository import InterviewerRepository
from app.llm.service import LlmError, LlmService
from app.practice.feedback import (
    FeedbackParseError,
    build_feedback_message,
    has_candidate_answers,
    parse_feedback,
)
from app.practice.speech import speak
from app.profiles.models import Profile
from app.profiles.repository import ProfileRepository
from app.settings.repository import SettingsRepository
from app.stt.base import SttError, SttFactory, SttStream, TranscriptEvent
from app.tts.base import AudioPlayer, TextToSpeech, TtsError

logger = logging.getLogger(__name__)

# Aday bu kadar susunca model cevabın bitip bitmediğine bakar.
CHECK_PAUSE_SECONDS = 0.8
# Model "bitmedi" derse aday en fazla bu kadar susana kadar beklenir.
THINKING_PAUSE_SECONDS = 6.0
# Karar alınamazsa (ör. Claude hatası) sabit bekleme kullanılır.
ANSWER_PAUSE_SECONDS = 2.5
# Model kapanış işaretini unutursa mülakat bu kadar ek turdan sonra biter.
SAFETY_EXTRA_TURNS = 2
# Mülakatçı üst üste bu kadar tur konuşamazsa (ör. Claude proxy'si kapalı) mülakat durur.
MAX_FAILED_INTERVIEWER_TURNS = 2
# Mülakatçı sustuktan sonra hoparlörde/odada kalan yankı için mikrofon biraz daha kapalı kalır.
ECHO_TAIL_SECONDS = 0.3

Phase = Literal["idle", "interviewer", "candidate", "ended"]
Send = Callable[[dict[str, Any]], Awaitable[None]]


class PracticeSession:
    def __init__(
        self,
        send: Send,
        stt_factory: SttFactory,
        llm: LlmService,
        tts: TextToSpeech,
        player: AudioPlayer,
        interviewers: InterviewerRepository,
        profiles: ProfileRepository,
        user_settings: SettingsRepository,
        answer_pause_seconds: float = ANSWER_PAUSE_SECONDS,
        check_pause_seconds: float = CHECK_PAUSE_SECONDS,
        thinking_pause_seconds: float = THINKING_PAUSE_SECONDS,
        feed: InterviewerFeed | None = None,
        echo_tail_seconds: float = ECHO_TAIL_SECONDS,
    ) -> None:
        self._send = send
        self._stt_factory = stt_factory
        self._llm = llm
        self._tts = tts
        self._player = player
        self._interviewers = interviewers
        self._profiles = profiles
        self._user_settings = user_settings
        self._answer_pause_seconds = answer_pause_seconds
        self._check_pause_seconds = check_pause_seconds
        self._thinking_pause_seconds = thinking_pause_seconds
        self._echo_tail_seconds = echo_tail_seconds
        # Mikrofonun açılacağı döngü zamanı; None iken mikrofon kapalıdır.
        self._mic_opens_at: float | None = None
        self._interviewer: Interviewer | None = None
        self._candidate: Profile | None = None
        self._stream: SttStream | None = None
        self._pump_task: asyncio.Task[None] | None = None
        self._turn_task: asyncio.Task[None] | None = None
        self._pause_task: asyncio.Task[None] | None = None
        self._feedback_task: asyncio.Task[None] | None = None
        self._phase: Phase = "idle"
        self._history: tuple[tuple[str, str], ...] = ()
        self._next_line_id = 1
        self._line_id = 0
        self._spoken: tuple[str, ...] = ()
        self._answer_finals: tuple[str, ...] = ()
        self._answer_interim = ""
        self._feed = feed
        self._is_feeding = False
        self._failed_turns = 0

    @property
    def phase(self) -> Phase:
        return self._phase

    # --- yaşam döngüsü ---

    async def start(self, interviewer_id: int, candidate_profile_id: int | None) -> None:
        await self._cancel_feedback()
        await self._shutdown()
        interviewer = await asyncio.to_thread(self._interviewers.find_by_id, interviewer_id)
        if interviewer is None:
            await self._error("Seçilen mülakatçı bulunamadı")
            return
        candidate = None
        if candidate_profile_id is not None:
            candidate = await asyncio.to_thread(self._profiles.find_by_id, candidate_profile_id)
            if candidate is None:
                await self._error("Seçilen aday profili bulunamadı")
                return
        try:
            stream = await self._stt_factory(False)
        except SttError as error:
            await self._error(f"Mikrofon yazıya dökülemiyor: {error}")
            return
        self._interviewer = interviewer
        self._candidate = candidate
        self._history = ()
        self._failed_turns = 0
        self._stream = stream
        self._pump_task = asyncio.create_task(self._pump(stream))
        if self._feed is not None:
            self._feed.practice_started()
            self._is_feeding = True
        await self._send(
            {
                "type": "practice_started",
                "interviewer": {"id": interviewer.id, "name": interviewer.name},
            }
        )
        self._begin_interviewer_turn()

    async def stop(self, notify: bool = True) -> None:
        await self._shutdown()
        if notify:
            await self._send({"type": "practice_stopped"})

    async def close(self) -> None:
        """Bağlantı kapandı: her şey, bekleyen geri bildirim dahil durur."""
        await self._cancel_feedback()
        await self.stop(notify=False)

    async def _shutdown(self) -> None:
        tasks = [
            task
            for task in (self._turn_task, self._pause_task, self._pump_task)
            if task is not None and task is not asyncio.current_task()
        ]
        stream = self._stream
        self._turn_task = None
        self._pause_task = None
        self._pump_task = None
        self._stream = None
        self._phase = "idle"
        self._mic_opens_at = None
        if self._feed is not None and self._is_feeding:
            self._feed.practice_finished()
            self._is_feeding = False
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        if stream is not None:
            await stream.close()

    # --- mikrofon ---

    async def handle_audio(self, pcm: bytes) -> None:
        # Deepgram sessizlikte bağlantıyı kapatmasın diye ses her zaman iletilir.
        if self._stream is None:
            return
        payload = pcm if self._is_mic_open() else bytes(len(pcm))
        try:
            await self._stream.send_audio(payload)
        except SttError as error:
            await self._lose_mic(str(error))

    def _is_mic_open(self) -> bool:
        if self._phase != "candidate" or self._mic_opens_at is None:
            return False
        return asyncio.get_running_loop().time() >= self._mic_opens_at

    async def handle_source_lost(self) -> None:
        await self._lose_mic("Mikrofon koptu")

    async def _pump(self, stream: SttStream) -> None:
        reason = "Yazıya dökme bağlantısı kapandı"
        try:
            async for event in stream.events():
                await self._on_transcript(event)
        except SttError as error:
            reason = str(error)
        except Exception:
            # Okuma görevi sessizce ölürse aday konuşur ama hiçbir şey duyulmaz.
            logger.exception("Deneme mülakatında yazıya döküm düştü")
            reason = "Yazıya dökme beklenmedik şekilde durdu"
        if self._stream is stream:
            await self._lose_mic(reason)

    async def _lose_mic(self, reason: str) -> None:
        if self._stream is None:
            return
        await self._error(f"Mikrofon dinlenemiyor; deneme mülakatı durdu ({reason})")
        await self.stop()

    # --- adayın sırası ---

    async def _on_transcript(self, event: TranscriptEvent) -> None:
        if self._phase != "candidate":
            return
        self._cancel_pause()
        if event.is_final:
            self._answer_finals = (*self._answer_finals, event.text)
            self._answer_interim = ""
            self._pause_task = asyncio.create_task(self._end_after_pause())
        else:
            self._answer_interim = event.text
        await self._send_line(TURN_CANDIDATE, self._candidate_text(), is_final=False)

    def _candidate_text(self) -> str:
        parts = (*self._answer_finals, self._answer_interim)
        return " ".join(part for part in parts if part)

    async def _end_after_pause(self) -> None:
        await asyncio.sleep(self._check_pause_seconds)
        wait = await self._remaining_wait()
        if wait > 0:
            await asyncio.sleep(wait)
        self._pause_task = None
        await self._end_candidate_turn()

    async def _remaining_wait(self) -> float:
        """Kısa susmadan sonra daha ne kadar bekleneceği; cevap bittiyse 0."""
        try:
            user_settings = await asyncio.to_thread(self._user_settings.get)
            is_done = await self._llm.is_answer_complete(
                self._last_question(), self._candidate_text(), user_settings.translate_model
            )
        except LlmError as error:
            logger.warning("Cevabın bittiği anlaşılamadı, sabit bekleniyor: %s", error)
            return self._answer_pause_seconds - self._check_pause_seconds
        return 0.0 if is_done else self._thinking_pause_seconds - self._check_pause_seconds

    def _last_question(self) -> str:
        for role, text in reversed(self._history):
            if role == TURN_INTERVIEWER:
                return text
        return ""

    async def done_speaking(self) -> None:
        """Aday "Bitirdim" dedi: susma süresini beklemeden sıra mülakatçıya geçer."""
        self._cancel_pause()
        await self._end_candidate_turn()

    def _cancel_pause(self) -> None:
        if self._pause_task is not None and self._pause_task is not asyncio.current_task():
            self._pause_task.cancel()
        self._pause_task = None

    async def _end_candidate_turn(self) -> None:
        if self._phase != "candidate":
            return
        # Faz hemen değişir; aynı anda gelen ikinci bitiş isteği yok sayılır.
        self._phase = "interviewer"
        text = self._candidate_text()
        await self._send_line(TURN_CANDIDATE, text, is_final=True)
        self._history = (*self._history, (TURN_CANDIDATE, text))
        self._begin_interviewer_turn()

    # --- mülakatçının sırası ---

    def _begin_interviewer_turn(self) -> None:
        self._phase = "interviewer"
        self._mic_opens_at = None
        self._set_speaking(True)
        self._line_id = self._take_line_id()
        self._spoken = ()
        self._turn_task = asyncio.create_task(self._interviewer_turn())

    async def _interviewer_turn(self) -> None:
        assert self._interviewer is not None
        interviewer = self._interviewer
        await self._send({"type": "practice_state", "state": "interviewer"})
        is_closing = False
        try:
            user_settings = await asyncio.to_thread(self._user_settings.get)
            chunks = self._llm.stream_interviewer_turn(
                build_interviewer_system(interviewer, self._candidate),
                build_interviewer_messages(self._history, interviewer.question_count),
                user_settings.translate_model,
            )
            is_closing = await speak(
                chunks, self._tts, self._player, interviewer.voice, self._on_spoken
            )
            self._failed_turns = 0
        except Exception as error:
            if not isinstance(error, (LlmError, TtsError)):
                # Beklenmeyen hata da tur hatası sayılır; yoksa "konuşuyor" bayrağı
                # takılı kalır ve bağlı Copilot oturumlarının mikrofonu susar.
                logger.exception("Mülakatçı turu beklenmedik şekilde düştü")
            self._failed_turns += 1
            if self._failed_turns >= MAX_FAILED_INTERVIEWER_TURNS:
                await self._give_up(error)
                return
            await self._error(f"Mülakatçı konuşamadı: {error}")
        text = " ".join(self._spoken)
        await self._send_line(TURN_INTERVIEWER, text, is_final=True)
        if text:
            self._history = (*self._history, (TURN_INTERVIEWER, text))
        if is_closing or self._is_over_limit(interviewer):
            await self._finish()
            return
        await self._begin_candidate_turn()

    async def _give_up(self, error: Exception) -> None:
        """Claude ya da ses servisi düzelmiyor: aday boşuna konuşmasın diye mülakat durur."""
        self._set_speaking(False)
        await self._error(
            "Mülakatçı üst üste konuşamadı; deneme mülakatı durdu. Claude proxy'sini"
            f" (giriş/oturum) kontrol edip yeniden başlat. ({error})"
        )
        await self.stop()

    async def _on_spoken(self, sentence: str) -> None:
        self._spoken = (*self._spoken, sentence)
        await self._send_line(TURN_INTERVIEWER, " ".join(self._spoken), is_final=False)
        if self._feed is not None:
            # Copilot cümleyi, hoparlörden çıktığı anda duymuş gibi alır.
            await self._feed.publish(sentence)

    def _is_over_limit(self, interviewer: Interviewer) -> bool:
        turns = sum(1 for role, _ in self._history if role == TURN_INTERVIEWER)
        limit = interviewer.question_count + 1 + EXTRA_TURNS_BEFORE_CLOSING + SAFETY_EXTRA_TURNS
        return turns >= limit

    async def _begin_candidate_turn(self) -> None:
        self._set_speaking(False)
        self._turn_task = None
        self._line_id = self._take_line_id()
        self._answer_finals = ()
        self._answer_interim = ""
        self._mic_opens_at = asyncio.get_running_loop().time() + self._echo_tail_seconds
        self._phase = "candidate"
        await self._send({"type": "practice_state", "state": "candidate"})

    async def _finish(self) -> None:
        self._turn_task = None
        await self._shutdown()
        self._phase = "ended"
        await self._send({"type": "practice_ended"})

    # --- geri bildirim ---

    async def request_feedback(self) -> None:
        """Son mülakatın geri bildirimini arka planda hazırlar."""
        await self._cancel_feedback()
        self._feedback_task = asyncio.create_task(self._write_feedback())

    async def _cancel_feedback(self) -> None:
        task = self._feedback_task
        self._feedback_task = None
        if task is None or task is asyncio.current_task():
            return
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    async def _write_feedback(self) -> None:
        if self._interviewer is None or not has_candidate_answers(self._history):
            await self._feedback_failed("Geri bildirim için en az bir cevap vermiş olmalısın.")
            return
        message = build_feedback_message(
            self._history, self._interviewer.position, self._interviewer.company
        )
        try:
            user_settings = await asyncio.to_thread(self._user_settings.get)
            text = await self._llm.write_feedback(message, user_settings.answer_model)
            feedback = parse_feedback(text)
        except LlmError as error:
            await self._feedback_failed(f"Geri bildirim hazırlanamadı: {error}")
            return
        except FeedbackParseError as error:
            logger.warning("Geri bildirim çözümlenemedi: %s", error)
            await self._feedback_failed("Geri bildirim hazırlanamadı, tekrar dene.")
            return
        self._feedback_task = None
        await self._send({"type": "practice_feedback", "feedback": feedback.model_dump()})

    async def _feedback_failed(self, message: str) -> None:
        self._feedback_task = None
        await self._send({"type": "practice_feedback_failed", "message": message})

    # --- yardımcılar ---

    def _set_speaking(self, is_speaking: bool) -> None:
        if self._feed is not None and self._is_feeding:
            self._feed.set_speaking(is_speaking)

    def _take_line_id(self) -> int:
        line_id = self._next_line_id
        self._next_line_id += 1
        return line_id

    async def _send_line(self, role: str, text: str, is_final: bool) -> None:
        await self._send(
            {
                "type": "practice_line",
                "id": self._line_id,
                "role": role,
                "text": text,
                "is_final": is_final,
            }
        )

    async def _error(self, message: str) -> None:
        await self._send({"type": "error", "message": message})
