import random

from app.copilot.lines import (
    InterviewerScript,
    MarkerFilter,
    Question,
    line_note,
    parse_questions,
    pick_questions,
)
from app.copilot.partner import Utterance
from app.interviewers.models import Interviewer
from app.interviewers.prompts import END_MARKER
from app.profiles.models import Profile

NOTES = """Be friendly.
QUESTIONS:
1. Tell me about yourself. (always)
2. Why this position?
3. Why our company?
4. How long have you studied English?
5. When can you start and end? (always)
6. Are you going alone?
"""


def _interviewer(notes: str = NOTES, question_count: int = 4) -> Interviewer:
    return Interviewer(
        id=1,
        name="Emily",
        company="Seaside Inflatable Park",
        notes=notes,
        question_count=question_count,
        created_at="",
        updated_at="",
    )


def _candidate() -> Profile:
    return Profile(id=2, name="Alex", cv="I worked in Didim.", created_at="", updated_at="")


def test_parse_questions_reads_numbered_lines_and_always_tag():
    questions = parse_questions(NOTES)

    assert [question.text for question in questions] == [
        "Tell me about yourself.",
        "Why this position?",
        "Why our company?",
        "How long have you studied English?",
        "When can you start and end?",
        "Are you going alone?",
    ]
    assert [question.is_required for question in questions] == [
        True, False, False, False, True, False,
    ]


def test_parse_questions_without_list_returns_empty():
    assert parse_questions("Just be friendly and ask about experience.") == ()


def test_pick_questions_keeps_required_and_original_order():
    questions = parse_questions(NOTES)

    for seed in range(20):
        picked = pick_questions(questions, 4, random.Random(seed))
        assert len(picked) == 4
        assert picked[0] == "Tell me about yourself."
        assert "When can you start and end?" in picked
        order = [question.text for question in questions]
        assert list(picked) == sorted(picked, key=order.index)


def test_pick_questions_varies_between_interviews():
    questions = parse_questions(NOTES)

    plans = {pick_questions(questions, 4, random.Random(seed)) for seed in range(20)}

    assert len(plans) > 1


def test_pick_questions_returns_all_when_count_is_large():
    questions = parse_questions(NOTES)

    assert len(pick_questions(questions, 15, random.Random(0))) == len(questions)


def test_pick_questions_never_drops_required_ones():
    questions = (
        Question("A", True),
        Question("B", True),
        Question("C", True),
        Question("D", False),
    )

    assert pick_questions(questions, 2, random.Random(0)) == ("A", "B", "C")


def test_line_note_opens_on_first_turn():
    note = line_note(0, ("Q1", "Q2"), question_count=5)

    assert "Open the interview" in note
    assert "Q1" not in note


def test_line_note_asks_next_planned_question_then_closes():
    plan = ("Q1", "Q2")

    assert "next planned question" in line_note(1, plan, question_count=5)
    assert END_MARKER in line_note(len(plan) + 20, plan, question_count=5)


def test_line_note_without_plan_falls_back_to_practice_stages():
    assert "stage 2" in line_note(1, (), question_count=6)


def test_marker_filter_hides_marker_split_across_chunks():
    marker = MarkerFilter()

    parts = [marker.feed(chunk) for chunk in ("Thanks, bye! [E", "ND]")]

    assert "".join(parts) + marker.flush() == "Thanks, bye! "
    assert marker.is_closing


def test_marker_filter_releases_text_that_only_looks_like_marker():
    marker = MarkerFilter()

    first = marker.feed("Room [")
    second = marker.feed("B] is free")

    assert first + second + marker.flush() == "Room [B] is free"
    assert not marker.is_closing


def test_script_system_adds_reader_guidance_and_plan():
    script = InterviewerScript.create(_interviewer(), _candidate(), random.Random(0))

    system = script.system()
    text = "\n".join(block["text"] for block in system)

    assert "reads each of your turns aloud" in text
    assert "Tell me about yourself." in text
    assert "I worked in Didim." in text
    assert len(script.plan) == 4


def test_script_messages_map_user_to_interviewer_and_merge_turns():
    script = InterviewerScript.create(_interviewer(), None, random.Random(0))
    history = (
        Utterance(1, "me", "Hi, I'm Emily."),
        Utterance(2, "me", "How are you?"),
        Utterance(3, "them", "I'm good, thanks."),
        Utterance(0, "suggested", "ignored"),
    )

    messages = script.messages(history)

    assert [message["role"] for message in messages] == ["user", "assistant", "user"]
    assert messages[1]["content"] == "Hi, I'm Emily.\nHow are you?"
    assert messages[2]["content"].startswith("I'm good, thanks.")
    assert "next planned question" in messages[2]["content"]


def test_script_messages_on_empty_history_ask_for_opening():
    script = InterviewerScript.create(_interviewer(), None, random.Random(0))

    messages = script.messages(())

    assert len(messages) == 1
    assert "Open the interview" in messages[0]["content"]


def test_line_note_leaves_room_for_a_follow_up_per_question():
    plan = tuple(f"Q{index}" for index in range(9))

    assert "next planned question" in line_note(2 * len(plan), plan, question_count=9)
    assert "Stop asking new questions" in line_note(2 * len(plan) + 1, plan, question_count=9)


def test_next_question_note_encourages_follow_ups_and_no_rushing():
    note = line_note(1, ("Q1",), question_count=5)

    assert "follow-up" in note
    assert "Do not rush" in note
