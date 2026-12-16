"""Copilot'un mülakatçı rolü: kullanıcının adaya okuyacağı sıradaki cümleyi yazar.

Ne söyleneceğini (istem, soru planı) InterviewerScript belirler; bu sınıf
cümleyi modelden akış hâlinde alıp arayüze iletir ve en son okunan cümleyi
hatırlar. Ne zaman yazılacağına oturum karar verir.
"""

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import aclosing
from typing import Any

from app.copilot.gated_sender import GatedSender
from app.copilot.lines import InterviewerScript, MarkerFilter
from app.copilot.partner import Utterance
from app.interviewers.models import Interviewer
from app.llm.service import LlmError, LlmService
from app.settings.repository import SettingsRepository

Send = Callable[[dict[str, Any]], Awaitable[None]]


class InterviewerRole:
    def __init__(
        self,
        script: InterviewerScript,
        send: Send,
        llm: LlmService,
        user_settings: SettingsRepository,
    ) -> None:
        self._script = script
        self._send = send
        self._llm = llm
        self._user_settings = user_settings
        # Adayın cevabı bitti mi diye bakılırken sorulan soru budur.
        self._last_line = ""

    @property
    def interviewer(self) -> Interviewer:
        return self._script.interviewer

    def summary(self) -> dict[str, Any]:
        return {"id": self.interviewer.id, "name": self.interviewer.name}

    def is_answer_complete(self, answer: str, model: str) -> Awaitable[bool]:
        """Aday, son okunan cümleye verdiği cevabı bitirdi mi?"""
        return self._llm.is_answer_complete(self._last_line, answer, model)

    async def stream_line(
        self,
        line_id: int,
        history: tuple[Utterance, ...],
        confirmation: asyncio.Task[bool] | None,
    ) -> str | None:
        """Sıradaki cümleyi akıtır; geçerli olduysa cümleyi, olmadıysa None döner.

        Yazılan cümle geçmişe girmez; geçmişte yalnızca gerçekten söylenen vardır.
        """
        system = self._script.system()
        messages = self._script.messages(history)
        out = GatedSender(self._send, confirmation)
        await out.send({"type": "answer_start", "id": line_id})
        marker = MarkerFilter()
        chunks: list[str] = []
        try:
            user_settings = await asyncio.to_thread(self._user_settings.get)
            stream = self._llm.stream_interviewer_turn(
                system, messages, user_settings.translate_model
            )
            # İptalde Claude akışı GC'yi beklemeden hemen kapanır.
            async with aclosing(stream) as deltas:
                async for delta in deltas:
                    await _send_text(out, line_id, marker.feed(delta), chunks)
            await _send_text(out, line_id, marker.flush(), chunks)
        except LlmError as error:
            await out.send({"type": "answer_error", "id": line_id, "message": str(error)})
            await out.wait_for_confirmation()
            return None
        if not await out.wait_for_confirmation():
            return None
        line = "".join(chunks).strip()
        self._last_line = line or self._last_line
        await out.send({"type": "answer_done", "id": line_id, "is_final": marker.is_closing})
        return line or None


async def _send_text(out: GatedSender, line_id: int, text: str, chunks: list[str]) -> None:
    if not text:
        return
    chunks.append(text)
    await out.send({"type": "answer_delta", "id": line_id, "text": text})
