"""Tek bir mülakat oturumu: ses -> transkript -> çeviri -> cevap."""

import asyncio
import logging
import random
from collections.abc import Awaitable, Callable, Coroutine
from contextlib import aclosing
from typing import Any

from app.copilot.gated_sender import GatedSender
from app.copilot.interviewer_role import InterviewerRole
from app.copilot.lines import InterviewerScript
from app.copilot.partner import Names, Utterance, answer_history, recent_for_tag
from app.copilot.protocol import MODE_SOURCES, SOURCE_MIC, SOURCE_SYSTEM
from app.copilot.sources import AudioSources
from app.interviewers.feed import InterviewerFeed
from app.interviewers.repository import InterviewerRepository
from app.llm.prompts import (
    ROLE_CANDIDATE,
    ROLE_INTERVIEWER,
    ROLE_PARTNER,
    ROLE_SUGGESTED,
    natural_speech_key,
)
from app.llm.service import LlmError, LlmService
from app.llm.tagging import SPEAKER_PARTNER, Tag, person_name
from app.profiles.models import Profile
from app.profiles.repository import ProfileRepository
from app.settings.repository import SettingsRepository
from app.stt.base import SttFactory, TranscriptEvent

logger = logging.getLogger(__name__)

MAX_HISTORY_FOR_ANSWER = 60
# Mülakatçı bu kadar sessiz kalınca sözünü bitirdiği kabul edilir.
QUESTION_PAUSE_SECONDS = 0.5
QUESTION_MARK = "?"
# Mülakatçı rolünde aday bu kadar susunca cevabını bitirip bitirmediğine bakılır.
ANSWER_PAUSE_SECONDS = 1.5
ROLE_MODE_CANDIDATE = "candidate"
ROLE_MODE_INTERVIEWER = "interviewer"
# Önerilen cevaplar transkripte girer ama çeviri kimliği taşımaz.
SUGGESTION_UTTERANCE_ID = 0
TRANSLATION_CONTEXT_SIZE = 3
PARTNER_NOT_FOUND = "Ortak aday profili bulunamadı"

Send = Callable[[dict[str, Any]], Awaitable[None]]


class CopilotSession:
    def __init__(
        self,
        send: Send,
        stt_factory: SttFactory,
        llm: LlmService,
        profiles: ProfileRepository,
        user_settings: SettingsRepository,
        question_pause_seconds: float = QUESTION_PAUSE_SECONDS,
        feed: InterviewerFeed | None = None,
        interviewers: InterviewerRepository | None = None,
        answer_pause_seconds: float = ANSWER_PAUSE_SECONDS,
        rng: random.Random | None = None,
    ) -> None:
        self._send = send
        self._sources = AudioSources(send, stt_factory, self._on_transcript, self._forget_open)
        self._llm = llm
        self._profiles = profiles
        self._user_settings = user_settings
        self._profile: Profile | None = None
        self._mode: str | None = None
        self._background: set[asyncio.Task[None]] = set()
        self._answer_task: asyncio.Task[None] | None = None
        self._history: tuple[Utterance, ...] = ()
        self._open_ids: dict[str, int] = {}
        self._next_id = 1
        self._next_answer_id = 1
        self._first_speaker: int | None = None
        self._question_pause_seconds = question_pause_seconds
        self._is_auto_answer = False
        self._is_natural_speech = False
        self._natural_speech_answers = 0
        # Bu indeksten önceki konuşma zaten cevaplandı.
        self._answered_upto = 0
        self._question_task: asyncio.Task[None] | None = None
        self._feed = feed
        # Ortak mülakat: aynı anda görüşülen diğer adayın profili.
        self._partner: Profile | None = None
        self._is_tag_error_reported = False
        # Mülakatçı rolü: kullanıcı mülakatçıdır, ona okuyacağı cümle yazılır.
        self._interviewers = interviewers
        self._answer_pause_seconds = answer_pause_seconds
        self._rng = rng or random.Random()
        self._role: InterviewerRole | None = None
        # Başlatmayı durdurmayan uyarılar; "started"dan sonra gönderilir ki arayüz
        # onları başarısız başlatma sanıp sesi kapatmasın.
        self._start_warnings: tuple[str, ...] = ()

    # --- yaşam döngüsü ---

    async def start(
        self,
        profile_id: int | None,
        mode: str,
        auto_answer: bool = False,
        natural_speech: bool = False,
        partner_profile_id: int | None = None,
        interviewer_id: int | None = None,
    ) -> None:
        """interviewer_id verilirse kullanıcı mülakatçıdır; profil adayın CV'sidir."""
        await self._shutdown()
        # Başlatma yarıda kalırsa önceki mülakatın rolü geride kalmasın.
        self._role = None
        self._start_warnings = ()
        if interviewer_id is not None:
            is_ready = await self._load_interviewer_role(interviewer_id, profile_id)
        else:
            is_ready = await self._load_candidate_role(profile_id, partner_profile_id)
        if not is_ready:
            return
        self._is_tag_error_reported = False
        self._mode = mode
        self._history = ()
        self._first_speaker = None
        self._is_auto_answer = auto_answer
        self._is_natural_speech = natural_speech
        self._natural_speech_answers = 0
        self._answered_upto = 0
        is_single_source = len(MODE_SOURCES[mode]) == 1
        failures = [
            await self._sources.open(source, diarize=is_single_source)
            for source in MODE_SOURCES[mode]
        ]
        if not self._sources.is_listening:
            reason = next((failure for failure in failures if failure), "bilinmeyen hata")
            await self._error(f"Yazıya dökme başlatılamadı: {reason}")
            return
        if self._feed is not None:
            self._feed.subscribe(self.handle_fed_interviewer)
        await self._send(self._started_message(mode))
        for warning in self._start_warnings:
            await self._error(warning)
        self._start_warnings = ()
        if self._role is not None:
            await self.generate_answer()

    def _started_message(self, mode: str) -> dict[str, Any]:
        role = self._role
        return {
            "type": "started",
            "mode": mode,
            "role": ROLE_MODE_INTERVIEWER if role else ROLE_MODE_CANDIDATE,
            "profile": _profile_summary(self._profile) if self._profile else None,
            "partner_name": person_name(self._partner) if self._partner else None,
            "interviewer": role.summary() if role else None,
        }

    async def _load_candidate_role(
        self, profile_id: int | None, partner_profile_id: int | None
    ) -> bool:
        profile = await self._find_profile(profile_id)
        if profile is None:
            await self._error("Seçilen profil bulunamadı")
            return False
        self._profile = profile
        self._partner, warning = await self._load_partner(partner_profile_id, profile.id)
        self._start_warnings = (warning,) if warning else ()
        self._role = None
        return True

    async def _load_interviewer_role(self, interviewer_id: int, profile_id: int | None) -> bool:
        """Mülakatçı profilini ve (varsa) mülakatçının önceden okuduğu aday CV'sini yükler."""
        interviewer = None
        if self._interviewers is not None:
            interviewer = await asyncio.to_thread(self._interviewers.find_by_id, interviewer_id)
        if interviewer is None:
            await self._error("Seçilen mülakatçı bulunamadı")
            return False
        candidate = await self._find_profile(profile_id)
        if profile_id is not None and candidate is None:
            await self._error("Seçilen profil bulunamadı")
            return False
        self._profile = candidate
        self._partner = None
        script = InterviewerScript.create(interviewer, candidate, self._rng)
        self._role = InterviewerRole(script, self._send, self._llm, self._user_settings)
        return True

    async def _find_profile(self, profile_id: int | None) -> Profile | None:
        if profile_id is None:
            return None
        return await asyncio.to_thread(self._profiles.find_by_id, profile_id)

    async def _load_partner(
        self, partner_id: int | None, profile_id: int
    ) -> tuple[Profile | None, str | None]:
        """Ortak adayı ve (bulunamadıysa) uyarıyı döner; kendi profilinle aynıysa yok sayılır."""
        if partner_id is None or partner_id == profile_id:
            return None, None
        partner = await asyncio.to_thread(self._profiles.find_by_id, partner_id)
        return partner, None if partner is not None else PARTNER_NOT_FOUND

    async def stop(self, notify: bool = True) -> None:
        await self._shutdown()
        self._role = None
        if notify:
            await self._send({"type": "stopped"})

    async def _shutdown(self) -> None:
        if self._feed is not None:
            self._feed.unsubscribe(self.handle_fed_interviewer)
        pump_tasks, streams = self._sources.detach()
        tasks = [*pump_tasks, *self._background]
        if self._answer_task is not None:
            tasks.append(self._answer_task)
        if self._question_task is not None:
            tasks.append(self._question_task)
        self._question_task = None
        self._background = set()
        self._answer_task = None
        self._open_ids = {}
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        for stream in streams:
            await stream.close()

    # --- ses kaynakları ---

    async def handle_audio(self, source: str, pcm: bytes) -> None:
        await self._sources.send_audio(source, pcm)

    async def handle_source_lost(self, source: str) -> None:
        await self._sources.mark_lost(source)

    def _forget_open(self, source: str) -> None:
        """Kopan kaynağın yarım kalan cümlesi bir daha tamamlanmaz."""
        self._open_ids = {key: value for key, value in self._open_ids.items() if key != source}

    # --- transkript ve çeviri ---

    def _role_for(self, source: str, speaker: int | None) -> str:
        if self._mode == "dual":
            return ROLE_CANDIDATE if source == SOURCE_MIC else ROLE_INTERVIEWER
        # Tek kaynak: ilk duyulan konuşmacı mülakatçıdır. Kullanıcı mülakatçıysa
        # bu kendisidir. Ayrıştırma yoksa (speaker None) her şey karşı tarafındır.
        if speaker is None:
            return ROLE_INTERVIEWER
        if self._role is not None and self._mode == SOURCE_SYSTEM:
            # Sistem sesi yalnızca karşıdaki adayı taşır; kullanıcının sesi orada yoktur.
            return ROLE_INTERVIEWER
        if self._first_speaker is None:
            self._first_speaker = speaker
        is_first = speaker == self._first_speaker
        if self._role is not None:
            return ROLE_CANDIDATE if is_first else ROLE_INTERVIEWER
        return ROLE_INTERVIEWER if is_first else ROLE_CANDIDATE

    def _role_during_practice(self, source: str) -> str | None:
        """Deneme mülakatı açıkken ses kaydından gelen konuşmanın rolü.

        Mülakatçının sözleri doğrudan aktarımdan geldiği için ses kaydındaki her
        konuşma adaya aittir. Hoparlörden duyulan mülakatçı sesi (sistem sesi ya da
        o konuşurken mikrofon) yok sayılır (None); aksi hâlde aynı cümle iki kez
        gelir ya da adayın cevabı sanılır.
        """
        assert self._feed is not None
        is_system_audio = self._mode == "dual" and source != SOURCE_MIC
        if self._feed.is_speaking or is_system_audio:
            return None
        return ROLE_CANDIDATE

    async def handle_fed_interviewer(self, text: str) -> None:
        """Deneme mülakatçısının cümlesi, sistem sesinden duyulmuş gibi işlenir."""
        if not self._sources.is_listening or not text.strip():
            return
        self._cancel_question_wait()
        utterance_id = self._next_id
        self._next_id += 1
        await self._send(
            {
                "type": "transcript",
                "id": utterance_id,
                "source": SOURCE_SYSTEM,
                "role": ROLE_INTERVIEWER,
                "text": text,
                "is_final": True,
            }
        )
        self._commit_utterance(utterance_id, ROLE_INTERVIEWER, text, is_taggable=False)

    async def _on_transcript(self, source: str, event: TranscriptEvent) -> None:
        if self._feed is not None and self._feed.is_active:
            practice_role = self._role_during_practice(source)
            if practice_role is None:
                return
            role = practice_role
        else:
            role = self._role_for(source, event.speaker)
        if role == ROLE_INTERVIEWER:
            # Mülakatçı hâlâ konuşuyor; soru bitmedi.
            self._cancel_question_wait()
        utterance_id = self._open_ids.get(source)
        if utterance_id is None:
            utterance_id = self._next_id
            self._next_id += 1
            self._open_ids = {**self._open_ids, source: utterance_id}
        await self._send(
            {
                "type": "transcript",
                "id": utterance_id,
                "source": source,
                "role": role,
                "text": event.text,
                "is_final": event.is_final,
            }
        )
        if not event.is_final:
            return
        self._open_ids = {key: value for key, value in self._open_ids.items() if key != source}
        self._commit_utterance(utterance_id, role, event.text)

    def _commit_utterance(
        self, utterance_id: int, role: str, text: str, is_taggable: bool = True
    ) -> None:
        """Biten cümleyi geçmişe ekler; mülakatçınınsa çevirir ve soru beklemeyi başlatır."""
        context = tuple(
            item.text for item in self._history if item.role == ROLE_INTERVIEWER
        )[-TRANSLATION_CONTEXT_SIZE:]
        if role == ROLE_INTERVIEWER and is_taggable and self._partner is not None:
            self._start_tagging(utterance_id, text)
        self._history = (*self._history, Utterance(utterance_id, role, text))
        if role != ROLE_INTERVIEWER:
            return
        self._spawn(self._translate(utterance_id, text, context))
        # Çakışan iki cümlede (ör. ses + deneme mülakatı akışı) önceki bekleme
        # sahipsiz kalıp ikinci bir cevap üretmesin.
        self._cancel_question_wait()
        if self._role is not None:
            self._question_task = asyncio.create_task(self._line_when_answer_ends(self._role))
        elif self._is_auto_answer:
            self._question_task = asyncio.create_task(self._answer_when_question_ends())

    async def _translate(
        self,
        utterance_id: int,
        text: str,
        context: tuple[str, ...],
        message_type: str = "translation",
    ) -> None:
        try:
            user_settings = await asyncio.to_thread(self._user_settings.get)
            translated = await self._llm.translate(text, context, user_settings.translate_model)
        except LlmError as error:
            await self._error(f"Çeviri yapılamadı: {error}")
            return
        await self._send({"type": message_type, "id": utterance_id, "text": translated})

    # --- ortak mülakat etiketleri ---
    # Etiketler cevabı beklemez ve engellemez; yalnızca geçmişi (kim konuştu,
    # soru kime yönelikti) düzeltir ki sonraki cevaplar konuşmanın akışını bilsin.

    def _names(self) -> Names:
        assert self._profile is not None and self._partner is not None
        return Names(me=person_name(self._profile), partner=person_name(self._partner))

    def _start_tagging(self, utterance_id: int, text: str) -> None:
        """Etiketi arka planda başlatır; geçmiş henüz bu cümleyi içermez."""
        recent = recent_for_tag(self._history, self._names())
        self._spawn(self._tag(utterance_id, text, recent))

    async def _tag(
        self, utterance_id: int, text: str, recent: tuple[tuple[str, str], ...]
    ) -> None:
        assert self._profile is not None and self._partner is not None
        try:
            user_settings = await asyncio.to_thread(self._user_settings.get)
            tag = await self._llm.tag_utterance(
                self._profile, self._partner, recent, text, user_settings.translate_model
            )
        except LlmError as error:
            await self._report_tag_error(error)
            return
        self._apply_tag(utterance_id, tag)
        message = {"type": "tag", "id": utterance_id, "speaker": tag.speaker}
        if tag.addressee is not None:
            message = {**message, "addressee": tag.addressee}
        await self._send(message)

    async def _report_tag_error(self, error: LlmError) -> None:
        """Etiket hatası bir kez bildirilir; sonra uygulama etiketsiz devam eder."""
        logger.warning("Konuşmacı etiketlenemedi: %s", error)
        if self._is_tag_error_reported:
            return
        self._is_tag_error_reported = True
        await self._error(f"Konuşmacı etiketlenemedi: {error}")

    def _apply_tag(self, utterance_id: int, tag: Tag) -> None:
        def updated(item: Utterance) -> Utterance:
            if item.id != utterance_id or item.role != ROLE_INTERVIEWER:
                return item
            if tag.speaker == SPEAKER_PARTNER:
                return Utterance(item.id, ROLE_PARTNER, item.text)
            return Utterance(item.id, item.role, item.text, tag.addressee)

        self._history = tuple(updated(item) for item in self._history)

    def set_natural_speech(self, enabled: bool) -> None:
        """Açıkken cevaplar dolgu sözcükleri ve küçük duraklamalar içerir."""
        self._is_natural_speech = enabled

    def _next_natural_speech(self, level: str) -> str | None:
        if not self._is_natural_speech:
            return None
        key = natural_speech_key(level, self._natural_speech_answers)
        self._natural_speech_answers += 1
        return key

    # --- hibrit mod (otomatik cevap) ---

    def set_auto_answer(self, enabled: bool) -> None:
        self._is_auto_answer = enabled
        # Mülakatçı rolünde sıradaki cümle her zaman kendiliğinden gelir.
        if not enabled and self._role is None:
            self._cancel_question_wait()

    def _cancel_question_wait(self) -> None:
        if self._question_task is not None:
            self._question_task.cancel()
            self._question_task = None

    def _unanswered_interviewer_text(self) -> str:
        return " ".join(
            item.text
            for item in self._history[self._answered_upto :]
            if item.role == ROLE_INTERVIEWER
        )

    async def _answer_when_question_ends(self) -> None:
        await asyncio.sleep(self._question_pause_seconds)
        text = self._unanswered_interviewer_text()
        if not text:
            return
        if text.rstrip().endswith(QUESTION_MARK):
            self._question_task = None
            await self.generate_answer()
            return
        await self._answer_if_question(text)

    async def _answer_if_question(self, text: str) -> None:
        """Soru algılama ile cevabı aynı anda başlatır; soru değilse cevabı atar."""
        if not await self._check_can_answer():
            return
        user_settings = await asyncio.to_thread(self._user_settings.get)
        check = asyncio.create_task(self._llm.is_question(text, user_settings.translate_model))
        answered_upto, answer = self._launch_answer(confirmation=check)
        await self._adopt_when_confirmed(check, answer, answered_upto, "Soru algılanamadı")

    async def _adopt_when_confirmed(
        self,
        check: asyncio.Task[bool],
        answer: asyncio.Task[None],
        answered_upto: int,
        failure: str,
    ) -> None:
        """Karar olumluysa erken başlayan cevabı geçerli yapar; değilse atar."""
        try:
            is_confirmed = await check
        except LlmError as error:
            await _cancel_all(answer)
            await self._error(f"{failure}: {error}")
            return
        except asyncio.CancelledError:
            # Karşı taraf konuşmaya devam etti; erken başlayan cevap geçersiz.
            await _cancel_all(check, answer)
            raise
        except Exception as error:
            # Beklenmeyen hatada da erken başlayan cevap sahipsiz kalmamalı.
            logger.exception("Erken cevap kararı beklenmedik şekilde düştü")
            await _cancel_all(answer)
            await self._error(f"{failure}: {error}")
            return
        if not is_confirmed:
            await _cancel_all(answer)
            return
        self._question_task = None
        await self._adopt_answer(answer, answered_upto)

    # --- mülakatçı rolü: okunacak cümle ---

    async def _line_when_answer_ends(self, role: InterviewerRole) -> None:
        """Aday susunca cevabı bitti mi diye bakar; bittiyse sıradaki cümleyi yazar."""
        await asyncio.sleep(self._answer_pause_seconds)
        answer = self._unanswered_interviewer_text()
        if not answer:
            return
        user_settings = await asyncio.to_thread(self._user_settings.get)
        check = asyncio.create_task(
            role.is_answer_complete(answer, user_settings.translate_model)
        )
        answered_upto, line = self._launch_line(role, confirmation=check)
        await self._adopt_when_confirmed(check, line, answered_upto, "Cevabın bittiği anlaşılamadı")

    def _launch_line(
        self, role: InterviewerRole, confirmation: asyncio.Task[bool] | None
    ) -> tuple[int, asyncio.Task[None]]:
        """Cümle, başlatıldığı andaki geçmişe göre yazılır."""
        line_id = self._take_answer_id()
        history = self._history
        task = asyncio.create_task(self._stream_line(role, line_id, history, confirmation))
        return len(history), task

    async def _stream_line(
        self,
        role: InterviewerRole,
        line_id: int,
        history: tuple[Utterance, ...],
        confirmation: asyncio.Task[bool] | None,
    ) -> None:
        line = await role.stream_line(line_id, history, confirmation)
        if line:
            self._spawn(self._translate(line_id, line, (), "answer_translation"))

    # --- cevap ---

    async def set_profile(self, profile_id: int) -> None:
        if self._role is not None:
            await self._error("Mülakatçı rolünde adayın CV'si mülakat sırasında değiştirilemez")
            return
        profile = await asyncio.to_thread(self._profiles.find_by_id, profile_id)
        if profile is None:
            await self._error("Seçilen profil bulunamadı")
            return
        self._profile = profile
        await self._send({"type": "profile_changed", "profile": _profile_summary(profile)})

    async def generate_answer(self) -> None:
        """Adaysan cevap önerir; mülakatçıysan sıradaki cümleyi hemen yazar."""
        if self._role is not None:
            self._cancel_question_wait()
            answered_upto, line = self._launch_line(self._role, confirmation=None)
            await self._adopt_answer(line, answered_upto)
            return
        if not await self._check_can_answer():
            return
        self._cancel_question_wait()
        answered_upto, answer = self._launch_answer(confirmation=None)
        await self._adopt_answer(answer, answered_upto)

    async def _check_can_answer(self) -> bool:
        if self._profile is None:
            await self._error("Önce bir profil seçip mülakatı başlat")
            return False
        if not self._history:
            await self._error("Henüz konuşma yok; cevap üretilemedi")
            return False
        return True

    def _launch_answer(
        self, confirmation: asyncio.Task[bool] | None
    ) -> tuple[int, asyncio.Task[None]]:
        """Cevap akışını başlatır; cevabın kapsadığı geçmiş uzunluğunu da döner."""
        assert self._profile is not None
        answer_id = self._take_answer_id()
        partner = person_name(self._partner) if self._partner else None
        history = answer_history(self._history[-MAX_HISTORY_FOR_ANSWER:], partner)
        task = asyncio.create_task(
            self._stream_answer(answer_id, self._profile, history, confirmation)
        )
        return len(self._history), task

    async def _adopt_answer(self, answer: asyncio.Task[None], answered_upto: int) -> None:
        """Cevabı geçerli cevap yapar; önceki cevap hâlâ akıyorsa durdurur."""
        previous = self._answer_task
        self._answer_task = answer
        self._answered_upto = answered_upto
        if previous is not None and previous is not answer:
            await _cancel_all(previous)

    async def _stream_answer(
        self,
        answer_id: int,
        profile: Profile,
        history: tuple[tuple[str, str], ...],
        confirmation: asyncio.Task[bool] | None,
    ) -> None:
        out = GatedSender(self._send, confirmation)
        await out.send({"type": "answer_start", "id": answer_id})
        chunks: list[str] = []
        try:
            # Ayarlar her cevapta yeniden okunur; değişiklik sonraki cevaba yansır.
            user_settings = await asyncio.to_thread(self._user_settings.get)
            stream = self._llm.stream_answer(
                profile,
                history,
                user_settings.answer_model,
                user_settings.answer_level,
                natural_speech=self._next_natural_speech(user_settings.natural_speech_level),
            )
            # İptalde Claude akışı GC'yi beklemeden hemen kapanır.
            async with aclosing(stream) as deltas:
                async for delta in deltas:
                    chunks.append(delta)
                    await out.send({"type": "answer_delta", "id": answer_id, "text": delta})
        except LlmError as error:
            await out.send({"type": "answer_error", "id": answer_id, "message": str(error)})
            await out.wait_for_confirmation()
            return
        if not await out.wait_for_confirmation():
            return
        self._remember_suggestion("".join(chunks))
        await out.send({"type": "answer_done", "id": answer_id})

    def _remember_suggestion(self, text: str) -> None:
        """Sonraki cevaplar aynı noktayı tekrar etmesin diye öneri geçmişe eklenir."""
        full_answer = text.strip()
        if full_answer:
            suggestion = Utterance(SUGGESTION_UTTERANCE_ID, ROLE_SUGGESTED, full_answer)
            self._history = (*self._history, suggestion)

    # --- yardımcılar ---

    def _take_answer_id(self) -> int:
        answer_id = self._next_answer_id
        self._next_answer_id += 1
        return answer_id

    def _spawn(self, coroutine: Coroutine[Any, Any, None]) -> None:
        task = asyncio.create_task(coroutine)
        self._background.add(task)
        task.add_done_callback(self._background.discard)

    async def _error(self, message: str) -> None:
        await self._send({"type": "error", "message": message})


async def _cancel_all(*tasks: asyncio.Task[Any]) -> None:
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


def _profile_summary(profile: Profile) -> dict[str, Any]:
    return {"id": profile.id, "name": profile.name}
