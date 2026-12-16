"""Deneme mülakatı bitince adaya verilen geri bildirim raporu."""

import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.interviewers.prompts import TURN_CANDIDATE, TURN_INTERVIEWER

MIN_SCORE = 1
MAX_SCORE = 10
SILENT_ANSWER = "(said nothing)"
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")

FEEDBACK_SYSTEM = f"""You are an experienced Work and Travel USA coach and \
English teacher. You get the transcript of a practice employer interview for a \
Work and Travel summer job (hotel, resort, restaurant, amusement park or similar) \
between an employer and a university student. It includes a short role-play \
where the employer played a guest or customer. The transcript comes from speech \
recognition, so ignore small recognition errors and missing punctuation; filler \
words such as um and uh are not transcribed and pronunciation cannot be heard, \
so do not judge either.

Give honest, specific and encouraging feedback the candidate can act on in the \
real interview. Judge it the way a real Work and Travel employer would: clear \
availability and dates, a positive and willing attitude, being fine with \
weekends, shifts and hard work, relevant experience told with a concrete \
example, polite and helpful customer language in the role-play, and English good \
enough to talk to guests. Quote or point to what the candidate actually said; do \
not give generic advice.

Reply with one JSON object only, no other text, with these keys:
- "overall_score": integer from {MIN_SCORE} to {MAX_SCORE} for the whole interview.
- "hire_decision": "hire", "maybe" or "no_hire", what this employer would \
most likely decide after this interview.
- "hire_reason": one or two sentences explaining that decision.
- "summary": two or three sentences on how the interview went overall.
- "strengths": two to four short points the candidate did well.
- "improvements": two to four short, concrete points to improve.
- "language_issues": up to six of the most important grammar or word mistakes \
the candidate made, each with "said" (the candidate's words), "correct" (the \
corrected version) and "explanation" (one short sentence on the rule).
- "better_phrases": up to five places where the candidate's English was correct \
but plain or unnatural, each with "said" (the candidate's words) and "better" \
(a more natural or more professional way to say it, useful at work).
- "answers": one item per real question the candidate answered, including the \
role-play (skip small talk), each with "question" (the employer's question or \
the guest's line, shortened), "answer" (the candidate's answer, shortened), \
"comment" (one or two sentences on that answer) and "better_answer" (a stronger \
version of the same answer the candidate could say, true to what they said, in \
simple, natural spoken English).

Write "hire_reason", "summary", "strengths", "improvements", every "comment" and \
every "explanation" in Turkish. Write "question", "answer", "better_answer", \
"said", "correct" and "better" in the language the interview was held in."""


class FeedbackParseError(Exception):
    """Model geçerli bir geri bildirim JSON'u döndürmedi."""


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class AnswerFeedback(_Frozen):
    question: str
    answer: str
    comment: str
    better_answer: str


class LanguageIssue(_Frozen):
    said: str
    correct: str
    explanation: str


class BetterPhrase(_Frozen):
    said: str
    better: str


HireDecision = Literal["hire", "maybe", "no_hire"]


class PracticeFeedback(_Frozen):
    overall_score: int = Field(ge=MIN_SCORE, le=MAX_SCORE)
    hire_decision: HireDecision
    hire_reason: str
    summary: str
    strengths: tuple[str, ...]
    improvements: tuple[str, ...]
    language_issues: tuple[LanguageIssue, ...] = ()
    better_phrases: tuple[BetterPhrase, ...] = ()
    answers: tuple[AnswerFeedback, ...]


def has_candidate_answers(history: tuple[tuple[str, str], ...]) -> bool:
    return any(role == TURN_CANDIDATE and text.strip() for role, text in history)


def build_feedback_message(
    history: tuple[tuple[str, str], ...], position: str, company: str
) -> str:
    role = " at ".join(part for part in (position.strip(), company.strip()) if part)
    lines = [
        f"{'Employer' if who == TURN_INTERVIEWER else 'Candidate'}: "
        f"{text.strip() or SILENT_ANSWER}"
        for who, text in history
    ]
    position_block = f"<position>{role}</position>\n" if role else ""
    return (
        f"{position_block}<transcript>\n" + "\n".join(lines) + "\n</transcript>\n\n"
        "Write the feedback JSON."
    )


def parse_feedback(text: str) -> PracticeFeedback:
    raw = _FENCE.sub("", text.strip())
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end < start:
        raise FeedbackParseError("Geri bildirim yanıtında JSON yok")
    try:
        return PracticeFeedback.model_validate(json.loads(raw[start : end + 1]))
    except (json.JSONDecodeError, ValidationError) as error:
        raise FeedbackParseError("Geri bildirim yanıtı beklenen biçimde değil") from error
