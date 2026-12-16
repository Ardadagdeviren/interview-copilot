import json

import pytest

from app.practice.feedback import (
    FEEDBACK_SYSTEM,
    FeedbackParseError,
    build_feedback_message,
    has_candidate_answers,
    parse_feedback,
)

HISTORY = (
    ("interviewer", "Tell me about yourself."),
    ("candidate", "I'm a backend developer with five years of Python."),
    ("interviewer", "Why Acme?"),
    ("candidate", ""),
)

VALID = {
    "overall_score": 7,
    "hire_decision": "hire",
    "hire_reason": "Müsaitliğin net ve isteklisin.",
    "summary": "İyi başladın.",
    "strengths": ["Net bir giriş"],
    "improvements": ["Örnek ver"],
    "language_issues": [
        {"said": "I am work in cafe", "correct": "I work in a cafe", "explanation": "Geniş zaman."}
    ],
    "better_phrases": [{"said": "I can do it", "better": "I'd be happy to take care of that"}],
    "answers": [
        {
            "question": "Tell me about yourself.",
            "answer": "I'm a backend developer with five years of Python.",
            "comment": "Kısa ama net.",
            "better_answer": "I'm a backend developer who...",
        }
    ],
}


def test_message_labels_each_turn_and_marks_silent_answers():
    message = build_feedback_message(HISTORY, "Backend Developer", "Acme")

    assert "<position>Backend Developer at Acme</position>" in message
    assert "Employer: Tell me about yourself." in message
    assert "Candidate: I'm a backend developer with five years of Python." in message
    assert "Candidate: (said nothing)" in message


def test_system_asks_for_turkish_feedback_and_answers_in_interview_language():
    assert "Turkish" in FEEDBACK_SYSTEM
    assert "better_answer" in FEEDBACK_SYSTEM
    assert "language the interview was held in" in FEEDBACK_SYSTEM


def test_system_judges_a_work_and_travel_employer_interview_with_language_notes():
    assert "Work and Travel" in FEEDBACK_SYSTEM
    assert "role-play" in FEEDBACK_SYSTEM
    for key in ("hire_decision", "language_issues", "better_phrases"):
        assert key in FEEDBACK_SYSTEM


def test_has_candidate_answers_ignores_silent_turns():
    assert has_candidate_answers(HISTORY)
    assert not has_candidate_answers((("interviewer", "Hi"), ("candidate", "  ")))


def test_parse_accepts_json_wrapped_in_a_code_fence():
    feedback = parse_feedback("```json\n" + json.dumps(VALID) + "\n```")

    assert feedback.overall_score == 7
    assert feedback.answers[0].better_answer == "I'm a backend developer who..."
    assert feedback.hire_decision == "hire"
    assert feedback.language_issues[0].correct == "I work in a cafe"
    assert feedback.better_phrases[0].better == "I'd be happy to take care of that"


def test_parse_allows_missing_language_lists():
    minimal = {k: v for k, v in VALID.items() if k not in ("language_issues", "better_phrases")}

    feedback = parse_feedback(json.dumps(minimal))

    assert feedback.language_issues == ()
    assert feedback.better_phrases == ()


def test_parse_rejects_out_of_range_score_and_garbage():
    with pytest.raises(FeedbackParseError):
        parse_feedback(json.dumps({**VALID, "overall_score": 42}))
    with pytest.raises(FeedbackParseError):
        parse_feedback(json.dumps({**VALID, "hire_decision": "definitely"}))
    with pytest.raises(FeedbackParseError):
        parse_feedback("Sorry, I can't do that.")
