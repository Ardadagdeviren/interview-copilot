"""Mülakatçı rolü: Copilot kullanıcısı mülakatçıdır, Copilot ona sıradaki sözünü yazar.

Kullanıcı bir mülakatçı profili seçer ve o profilin yerine konuşur. Ekranında
söyleyeceği İngilizce cümle belirir, o da bunu karşıdaki adaya sesli okur.
Mülakatçının istemi deneme modundakiyle aynıdır; tek fark, sözlerin ses motoru
yerine bir insan tarafından okunmasıdır.
"""

import random
import re
from dataclasses import dataclass
from typing import Any

from app.copilot.partner import Utterance
from app.interviewers.models import Interviewer
from app.interviewers.prompts import (
    END_MARKER,
    TURN_CANDIDATE,
    TURN_INTERVIEWER,
    build_interviewer_system,
    build_turn_messages,
    stage_note,
)
from app.llm.prompts import ROLE_CANDIDATE, ROLE_INTERVIEWER
from app.profiles.models import Profile

# Notlardaki "1. Soru?" satırları ana soru listesidir.
_QUESTION_LINE = re.compile(r"^\s*\d+[.)]\s+(?P<text>.+?)\s*$", re.MULTILINE)
# Bu etiketle biten soru her mülakatta sorulur.
ALWAYS_TAG = "(always)"
# Her planlı soru için bir ek soruya yer kalır; mülakat acele etmez.
FOLLOW_UPS_PER_QUESTION = 1
# Ardından adayın soruları cevaplanır ve mülakat kapanır.
CLOSING_TURNS = 3

READER_GUIDANCE = """In this interview your words are not played by a speech \
engine: a colleague on the call reads each of your turns aloud to the candidate. \
The interviewer turns in the conversation are speech-recognition transcripts of \
what your colleague actually said, so they may differ a little from what you \
wrote; always continue from what was actually said. Your colleague is not a \
native English speaker, so use short sentences and common words that are easy to \
pronounce. Write only the next turn your colleague will say. Follow the director \
notes over the general interview stages above; there is no role-play unless the \
director note asks for one."""

OPENING_NOTE = (
    "Open the interview now: greet the candidate, introduce yourself and the park"
    " in a sentence or two, and add one line of small talk, such as how they are"
    " or where they are calling from. Do not ask the first planned question yet."
)
NEXT_QUESTION_NOTE = (
    "Do not rush: this is a relaxed conversation, not a checklist. React naturally"
    " to what the candidate just said, in a sentence that shows you listened. If"
    " you have not asked a follow-up about this answer yet, usually ask one short"
    " follow-up about something they mentioned, such as a detail of their"
    " experience, a place, a number or their dates, or a vague point. Otherwise ask"
    " the next planned question you have not asked yet, worded the same or very"
    " close. Never ask two questions in one turn. When every planned question has"
    " been asked, ask"
    " whether the candidate has any questions for you, answer them from the job and"
    " company information, and when they have none, close the interview and end"
    f" with {END_MARKER}."
)
WRAP_UP_NOTE = (
    "Stop asking new questions. Answer the candidate's question if they asked one,"
    " then ask if there is anything else. If they have no more questions, close the"
    f" interview and end with {END_MARKER}."
)
CLOSE_NOTE = (
    "Close the interview now: thank the candidate and say the sponsor will let them"
    f" know the decision soon. End with {END_MARKER}."
)


@dataclass(frozen=True)
class Question:
    text: str
    is_required: bool


def parse_questions(notes: str) -> tuple[Question, ...]:
    """Notlardaki numaralı soruları okur; "(always)" ile bitenler zorunludur."""
    questions = []
    for match in _QUESTION_LINE.finditer(notes):
        text = match.group("text")
        is_required = text.lower().endswith(ALWAYS_TAG)
        if is_required:
            text = text[: -len(ALWAYS_TAG)].rstrip()
        questions.append(Question(text, is_required))
    return tuple(questions)


def pick_questions(
    questions: tuple[Question, ...], count: int, rng: random.Random
) -> tuple[str, ...]:
    """Her mülakat için zorunlular + rastgele birkaç soru seçer; sıra korunur."""
    if len(questions) <= count:
        return tuple(question.text for question in questions)
    required = [index for index, question in enumerate(questions) if question.is_required]
    optional = [index for index, question in enumerate(questions) if not question.is_required]
    extra = rng.sample(optional, max(0, count - len(required)))
    chosen = set(required) | set(extra)
    return tuple(question.text for index, question in enumerate(questions) if index in chosen)


def line_note(interviewer_turns: int, plan: tuple[str, ...], question_count: int) -> str:
    """Sıradaki cümle için yönetmen notu; soru listesi yoksa deneme aşamaları kullanılır."""
    if not plan:
        return stage_note(interviewer_turns, question_count)
    if interviewer_turns == 0:
        return OPENING_NOTE
    question_limit = len(plan) * (1 + FOLLOW_UPS_PER_QUESTION)
    if interviewer_turns <= question_limit:
        return NEXT_QUESTION_NOTE
    if interviewer_turns <= question_limit + CLOSING_TURNS:
        return WRAP_UP_NOTE
    return CLOSE_NOTE


def _conversation(history: tuple[Utterance, ...]) -> tuple[tuple[str, str], ...]:
    """Copilot dökümünü mülakatçı konuşmasına çevirir.

    Bu rolde Copilot kullanıcısı (ROLE_CANDIDATE, "me") mülakatçının sırasını,
    karşı taraf (ROLE_INTERVIEWER, "them") adayın sırasını konuşur.

    Bir konuşma sırası yazıya dökülürken birkaç cümleye bölünür; ardışık
    cümleler birleştirilir ki tur sayısı doğru kalsın.
    """
    roles = {ROLE_CANDIDATE: TURN_INTERVIEWER, ROLE_INTERVIEWER: TURN_CANDIDATE}
    turns: list[tuple[str, str]] = []
    for item in history:
        role = roles.get(item.role)
        if role is None or not item.text.strip():
            continue
        if turns and turns[-1][0] == role:
            turns = [*turns[:-1], (role, f"{turns[-1][1]}\n{item.text}")]
        else:
            turns = [*turns, (role, item.text)]
    return tuple(turns)


def _plan_block(plan: tuple[str, ...]) -> str:
    if not plan:
        return READER_GUIDANCE
    numbered = "\n".join(f"{index}. {text}" for index, text in enumerate(plan, start=1))
    return (
        f"{READER_GUIDANCE}\n\nYour planned main questions for this interview, in"
        f" this order:\n{numbered}"
    )


@dataclass(frozen=True)
class InterviewerScript:
    interviewer: Interviewer
    candidate: Profile | None
    plan: tuple[str, ...]

    @classmethod
    def create(
        cls, interviewer: Interviewer, candidate: Profile | None, rng: random.Random
    ) -> "InterviewerScript":
        questions = parse_questions(interviewer.notes)
        plan = pick_questions(questions, interviewer.question_count, rng)
        return cls(interviewer, candidate, plan)

    def system(self) -> list[dict[str, Any]]:
        """Plan mülakat boyunca değişmez; önbellekten okunur."""
        guidance = {
            "type": "text",
            "text": _plan_block(self.plan),
            "cache_control": {"type": "ephemeral"},
        }
        return [*build_interviewer_system(self.interviewer, self.candidate), guidance]

    def messages(self, history: tuple[Utterance, ...]) -> list[dict[str, str]]:
        conversation = _conversation(history)
        interviewer_turns = sum(1 for role, _ in conversation if role == TURN_INTERVIEWER)
        note = line_note(interviewer_turns, self.plan, self.interviewer.question_count)
        return build_turn_messages(conversation, note)


class MarkerFilter:
    """Akan metinden bitiş işaretini ayıklar; parçalara bölünse bile gösterilmez."""

    def __init__(self) -> None:
        self._held = ""
        self.is_closing = False

    def feed(self, delta: str) -> str:
        text = self._held + delta
        if END_MARKER in text:
            self.is_closing = True
            text = text.replace(END_MARKER, "")
        cut = _partial_marker_start(text)
        self._held = text[cut:]
        return text[:cut]

    def flush(self) -> str:
        held = self._held
        self._held = ""
        return held


def _partial_marker_start(text: str) -> int:
    """Metnin sonu işaretin başlangıcına benziyorsa o kısmın başladığı yer."""
    longest = min(len(text), len(END_MARKER) - 1)
    for size in range(longest, 0, -1):
        if END_MARKER.startswith(text[-size:]):
            return len(text) - size
    return len(text)
