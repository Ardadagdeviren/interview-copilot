"""Ortak mülakatta geçmişin etiketli hâli: etiketleyiciye ve cevap modeline giden satırlar."""

from dataclasses import dataclass

from app.llm.prompts import ROLE_CANDIDATE, ROLE_INTERVIEWER, ROLE_PARTNER, ROLE_SUGGESTED
from app.llm.tagging import ADDRESSEE_BOTH, ADDRESSEE_ME, ADDRESSEE_PARTNER

# Etiketleyici son birkaç satırı görür; kim kime konuşuyor anlamaya yeter.
TAG_CONTEXT_SIZE = 6


@dataclass(frozen=True)
class Utterance:
    id: int
    role: str
    text: str
    # Mülakatçının sözü kime yönelikti (yalnızca ortak mülakatta dolar).
    addressee: str | None = None


@dataclass(frozen=True)
class Names:
    me: str
    partner: str


def _answer_prefix(addressee: str | None, partner: str) -> str:
    prefixes = {
        ADDRESSEE_ME: "[to the candidate] ",
        ADDRESSEE_PARTNER: f"[to {partner}] ",
        ADDRESSEE_BOTH: "[to both candidates] ",
    }
    return prefixes.get(addressee or "", "")


def answer_history(
    history: tuple[Utterance, ...], partner: str | None
) -> tuple[tuple[str, str], ...]:
    """Cevap modeline giden (rol, metin) çiftleri; mülakatçının sözüne alıcı eklenir."""
    if partner is None:
        return tuple((item.role, item.text) for item in history)
    return tuple(
        (
            item.role,
            _answer_prefix(item.addressee, partner) + item.text
            if item.role == ROLE_INTERVIEWER
            else item.text,
        )
        for item in history
    )


def _tag_label(item: Utterance, names: Names) -> str:
    if item.role == ROLE_PARTNER:
        return names.partner
    if item.role == ROLE_CANDIDATE:
        return names.me
    targets = {
        ADDRESSEE_ME: names.me,
        ADDRESSEE_PARTNER: names.partner,
        ADDRESSEE_BOTH: "both",
    }
    target = targets.get(item.addressee or "")
    return f"Interviewer (to {target})" if target else "Interviewer"


def recent_for_tag(history: tuple[Utterance, ...], names: Names) -> tuple[tuple[str, str], ...]:
    """Etiketleyiciye giden son satırlar; önerilen cevaplar söylenmemiş olabilir, atlanır."""
    spoken = [item for item in history if item.role != ROLE_SUGGESTED]
    return tuple((_tag_label(item, names), item.text) for item in spoken[-TAG_CONTEXT_SIZE:])
