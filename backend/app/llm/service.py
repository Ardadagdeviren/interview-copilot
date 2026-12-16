"""Claude ile çeviri ve cevap üretimi (EasyCLIProxyAPI üzerinden)."""

import logging
import re
from collections.abc import AsyncIterator
from typing import Any

import anthropic
from anthropic import AsyncAnthropic

from app.config import Settings
from app.llm.prompts import (
    QUESTION_SYSTEM,
    TRANSLATE_SYSTEM,
    build_answer_system,
    build_answer_user_message,
    build_question_user_message,
    build_translate_user_message,
)
from app.llm.tagging import TAG_SYSTEM, Tag, build_tag_user_message, parse_tag
from app.practice.feedback import FEEDBACK_SYSTEM
from app.practice.prompts import ANSWER_DONE_SYSTEM, build_answer_done_message
from app.profiles.models import Profile

logger = logging.getLogger(__name__)

TRANSLATE_MAX_TOKENS = 2_000
ANSWER_MAX_TOKENS = 16_000
TRANSLATE_EFFORT = "low"
QUESTION_MAX_TOKENS = 1_000
INTERVIEWER_MAX_TOKENS = 4_000
FEEDBACK_MAX_TOKENS = 16_000
QUESTION_VERDICT_YES = "YES"
ANSWER_DONE_VERDICT = "DONE"
REQUEST_TIMEOUT_SECONDS = 60.0
MODEL_LIST_TIMEOUT_SECONDS = 5.0
# output_config.effort yalnızca bu model ailelerinde kabul edilir.
_EFFORT_MODELS = re.compile(r"fable|mythos|(opus|sonnet|haiku)-5|opus-4-[5-8]|sonnet-4-6")


class LlmError(Exception):
    """Kullanıcıya gösterilebilir mesaj taşıyan Claude hatası."""


def _to_llm_error(error: anthropic.APIError) -> LlmError:
    if isinstance(error, anthropic.APIConnectionError):
        return LlmError("Claude proxy'sine bağlanılamadı (ANTHROPIC_BASE_URL çalışıyor mu?)")
    if isinstance(error, anthropic.AuthenticationError):
        return LlmError("Claude proxy anahtarı reddedildi (ANTHROPIC_API_KEY)")
    if isinstance(error, anthropic.NotFoundError):
        return LlmError("Model bulunamadı; .env içindeki model adını kontrol et")
    if isinstance(error, anthropic.RateLimitError):
        return LlmError("Claude istek sınırına takıldı, birazdan tekrar dene")
    if isinstance(error, anthropic.APIStatusError):
        return LlmError(f"Claude hatası (HTTP {error.status_code})")
    return LlmError("Claude isteği başarısız oldu")


def effort_options(model: str, effort: str) -> dict[str, dict[str, str]]:
    """Eski modeller effort parametresini reddeder; onlar için boş döner."""
    return {"output_config": {"effort": effort}} if _EFFORT_MODELS.search(model) else {}


def create_client(settings: Settings) -> AsyncAnthropic:
    return AsyncAnthropic(
        base_url=settings.anthropic_base_url,
        api_key=settings.anthropic_api_key or "missing-key",
        timeout=REQUEST_TIMEOUT_SECONDS,
    )


class LlmService:
    def __init__(self, client: AsyncAnthropic, settings: Settings) -> None:
        self._client = client
        self._settings = settings

    async def list_models(self) -> list[str]:
        try:
            page = await self._client.models.list(timeout=MODEL_LIST_TIMEOUT_SECONDS)
        except anthropic.APIError as error:
            logger.warning("Model listesi alınamadı: %s", error)
            return []
        return sorted(model.id for model in page.data if model.id.startswith("claude"))

    async def translate(self, text: str, context: tuple[str, ...], model: str) -> str:
        try:
            response = await self._client.messages.create(
                model=model,
                max_tokens=TRANSLATE_MAX_TOKENS,
                system=TRANSLATE_SYSTEM,
                **effort_options(model, TRANSLATE_EFFORT),
                messages=[
                    {"role": "user", "content": build_translate_user_message(text, context)}
                ],
            )
        except anthropic.APIError as error:
            logger.error("Çeviri isteği başarısız: %s", error)
            raise _to_llm_error(error) from error
        if response.stop_reason == "refusal":
            raise LlmError("Model bu bölümü çevirmeyi reddetti")
        return "".join(
            block.text for block in response.content if block.type == "text"
        ).strip()

    async def _verdict(self, system: str, content: str, model: str) -> str:
        """Kısa bir karar sorusu sorar; modelin büyük harfli yanıtını döndürür."""
        response = await self._client.messages.create(
            model=model,
            max_tokens=QUESTION_MAX_TOKENS,
            system=system,
            **effort_options(model, TRANSLATE_EFFORT),
            messages=[{"role": "user", "content": content}],
        )
        verdict = "".join(block.text for block in response.content if block.type == "text")
        return verdict.strip().upper()

    async def is_question(self, text: str, model: str) -> bool:
        """Mülakatçının adaydan şimdi cevap bekleyip beklemediğine karar verir."""
        try:
            verdict = await self._verdict(
                QUESTION_SYSTEM, build_question_user_message(text), model
            )
        except anthropic.APIError as error:
            logger.error("Soru algılama isteği başarısız: %s", error)
            raise _to_llm_error(error) from error
        return verdict.startswith(QUESTION_VERDICT_YES)

    async def tag_utterance(
        self,
        me: Profile,
        partner: Profile,
        recent: tuple[tuple[str, str], ...],
        text: str,
        model: str,
    ) -> Tag:
        """Ortak mülakatta cümleyi kimin söylediğini ve kime yöneldiğini bulur."""
        try:
            response = await self._client.messages.create(
                model=model,
                max_tokens=QUESTION_MAX_TOKENS,
                system=TAG_SYSTEM,
                **effort_options(model, TRANSLATE_EFFORT),
                messages=[
                    {
                        "role": "user",
                        "content": build_tag_user_message(me, partner, recent, text),
                    }
                ],
            )
        except anthropic.APIError as error:
            logger.error("Konuşmacı etiketleme isteği başarısız: %s", error)
            raise _to_llm_error(error) from error
        raw = "".join(block.text for block in response.content if block.type == "text")
        tag = parse_tag(raw)
        logger.info("Etiket: %s / %s", tag.speaker, tag.addressee)
        return tag

    async def is_answer_complete(self, question: str, answer: str, model: str) -> bool:
        """Deneme mülakatında susan adayın cevabını bitirip bitirmediğine karar verir."""
        try:
            verdict = await self._verdict(
                ANSWER_DONE_SYSTEM, build_answer_done_message(question, answer), model
            )
        except anthropic.APIError as error:
            logger.error("Cevap bitti mi isteği başarısız: %s", error)
            raise _to_llm_error(error) from error
        return verdict.startswith(ANSWER_DONE_VERDICT)

    async def stream_answer(
        self,
        profile: Profile,
        history: tuple[tuple[str, str], ...],
        model: str,
        level: str,
        natural_speech: str | None = None,
    ) -> AsyncIterator[str]:
        try:
            async with self._client.messages.stream(
                model=model,
                max_tokens=ANSWER_MAX_TOKENS,
                system=build_answer_system(profile),
                **effort_options(model, self._settings.answer_effort),
                messages=[
                    {
                        "role": "user",
                        "content": build_answer_user_message(history, level, natural_speech),
                    }
                ],
            ) as stream:
                async for text in stream.text_stream:
                    yield text
                final = await stream.get_final_message()
        except anthropic.APIError as error:
            logger.error("Cevap isteği başarısız: %s", error)
            raise _to_llm_error(error) from error
        if final.stop_reason == "refusal":
            raise LlmError("Model bu soruya cevap üretmeyi reddetti")

    async def stream_interviewer_turn(
        self,
        system: list[dict[str, Any]],
        messages: list[dict[str, str]],
        model: str,
    ) -> AsyncIterator[str]:
        """Deneme mülakatçısının sıradaki konuşmasını akış hâlinde üretir."""
        try:
            async with self._client.messages.stream(
                model=model,
                max_tokens=INTERVIEWER_MAX_TOKENS,
                system=system,
                **effort_options(model, TRANSLATE_EFFORT),
                messages=messages,
            ) as stream:
                async for text in stream.text_stream:
                    yield text
                final = await stream.get_final_message()
        except anthropic.APIError as error:
            logger.error("Mülakatçı isteği başarısız: %s", error)
            raise _to_llm_error(error) from error
        if final.stop_reason == "refusal":
            raise LlmError("Model mülakatçı konuşmasını üretmeyi reddetti")

    async def write_feedback(self, message: str, model: str) -> str:
        """Deneme mülakatının geri bildirim JSON'unu üretir."""
        try:
            response = await self._client.messages.create(
                model=model,
                max_tokens=FEEDBACK_MAX_TOKENS,
                system=FEEDBACK_SYSTEM,
                **effort_options(model, self._settings.answer_effort),
                messages=[{"role": "user", "content": message}],
            )
        except anthropic.APIError as error:
            logger.error("Geri bildirim isteği başarısız: %s", error)
            raise _to_llm_error(error) from error
        if response.stop_reason == "refusal":
            raise LlmError("Model geri bildirim yazmayı reddetti")
        return "".join(block.text for block in response.content if block.type == "text")
