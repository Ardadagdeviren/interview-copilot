"""Ortak mülakatta sistem sesindeki cümleyi etiketleme: kim konuştu, kime soruldu."""

import json
import re
from dataclasses import dataclass

from app.profiles.models import Profile

SPEAKER_INTERVIEWER = "interviewer"
SPEAKER_PARTNER = "partner"
ADDRESSEE_ME = "me"
ADDRESSEE_PARTNER = "partner"
ADDRESSEE_BOTH = "both"
ADDRESSEE_UNCLEAR = "unclear"

_SPEAKERS = frozenset({SPEAKER_INTERVIEWER, SPEAKER_PARTNER})
_ADDRESSEES = frozenset({ADDRESSEE_ME, ADDRESSEE_PARTNER, ADDRESSEE_BOTH, ADDRESSEE_UNCLEAR})
# Etiketleyiciye gönderilen özgeçmiş bu uzunlukta kesilir; isim ve ayırt edici
# deneyim için yeterli, istek kısa kalır.
MAX_BACKGROUND_CHARS = 1_500
PROFILE_NAME_SEPARATOR = " - "
_JSON_OBJECT = re.compile(r"\{.*?\}", re.DOTALL)


@dataclass(frozen=True)
class Tag:
    speaker: str
    # Yalnızca mülakatçı konuştuysa dolu.
    addressee: str | None


# Etiketleme başarısız olursa uygulama bugünkü gibi davranır.
FALLBACK_TAG = Tag(SPEAKER_INTERVIEWER, ADDRESSEE_UNCLEAR)

TAG_SYSTEM = (
    "You watch a live online job interview in which one interviewer talks to two"
    " candidates at the same time. Each candidate joins from their own computer."
    " You work for candidate ME. Everything you get was heard through ME's"
    " computer speakers, so it was said either by the interviewer or by the other"
    " candidate (PARTNER); ME's own voice never reaches you. The text comes from"
    " speech recognition: punctuation may be missing and names may be misspelled"
    " (for example a Turkish name like Özgür may appear as Ozgur, Oscar or Ozzy, and"
    " Mehmet as Mehmed or Memet).\n"
    "A candidate may be called by any part of their full name or by the whole name:"
    " someone named Mehmet Özgür may be called Mehmet, Özgür or Mehmet Özgür, and all"
    " of these mean the same person. Each candidate's also_called list gives every"
    " name that refers to them; match a name in the segment against both lists.\n"
    "Decide two things about the <new_segment>:\n"
    "1. speaker: \"interviewer\" if the interviewer said it (asking questions,"
    " explaining the job, reacting to answers), or \"partner\" if the other"
    " candidate said it (answering a question, talking about their own life,"
    " experience or plans). Use the backgrounds: a segment describing PARTNER's"
    " own experience, or answering a question just asked to PARTNER, is PARTNER.\n"
    "2. addressee, only when the speaker is the interviewer: \"me\" if it is"
    " directed at ME (by name, or a follow-up to ME's last answer), \"partner\" if"
    " it is directed at PARTNER, \"both\" if it is for both candidates (such as"
    " \"you two\", \"both of you\" or a general opening), or \"unclear\".\n"
    "Reply with one JSON object only, such as"
    " {\"speaker\": \"interviewer\", \"addressee\": \"partner\"}."
)


def person_name(profile: Profile) -> str:
    """Profil adının tire öncesi kısmı kişinin adıdır ("Alex - Seaside" -> "Alex")."""
    return profile.name.split(PROFILE_NAME_SEPARATOR, 1)[0].strip() or profile.name


def name_aliases(profile: Profile) -> tuple[str, ...]:
    """Tam ad ve her parçası; mülakatçı adayı bunlardan biriyle çağırabilir."""
    full = person_name(profile)
    parts = tuple(part for part in full.split() if part != full)
    return (full, *dict.fromkeys(parts))


def _background(label: str, profile: Profile) -> str:
    cv = profile.cv.strip()[:MAX_BACKGROUND_CHARS]
    aliases = ", ".join(name_aliases(profile))
    return (
        f"<{label} name=\"{person_name(profile)}\" also_called=\"{aliases}\">\n"
        f"{cv}\n</{label}>"
    )


def build_tag_user_message(
    me: Profile,
    partner: Profile,
    recent: tuple[tuple[str, str], ...],
    text: str,
) -> str:
    """recent: (etiket, metin) çiftleri, eskiden yeniye; etiket zaten okunur hâlde."""
    lines = "\n".join(f"{label}: {line}" for label, line in recent)
    return (
        f"{_background('me', me)}\n{_background('partner', partner)}\n"
        f"<recent_transcript>\n{lines}\n</recent_transcript>\n"
        f"<new_segment>\n{text}\n</new_segment>\n\n"
        "Who said the new segment, and if it was the interviewer, to whom?"
    )


def parse_tag(raw: str) -> Tag:
    """Modelin JSON cevabını okur; okunamazsa güvenli varsayılana döner."""
    match = _JSON_OBJECT.search(raw)
    if match is None:
        return FALLBACK_TAG
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return FALLBACK_TAG
    if not isinstance(data, dict):
        return FALLBACK_TAG
    speaker = str(data.get("speaker", "")).strip().lower()
    if speaker not in _SPEAKERS:
        return FALLBACK_TAG
    if speaker == SPEAKER_PARTNER:
        return Tag(SPEAKER_PARTNER, None)
    addressee = str(data.get("addressee", "")).strip().lower()
    return Tag(SPEAKER_INTERVIEWER, addressee if addressee in _ADDRESSEES else ADDRESSEE_UNCLEAR)
