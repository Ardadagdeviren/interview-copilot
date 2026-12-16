from app.interviewers.models import Interviewer
from app.interviewers.prompts import (
    END_MARKER,
    INTERVIEWER_INSTRUCTIONS,
    JOINED_MESSAGE,
    ROLEPLAY_CONTINUE,
    ROLEPLAY_END,
    ROLEPLAY_START,
    SILENT_MESSAGE,
    build_interviewer_messages,
    build_interviewer_system,
    stage_note,
)
from app.practice.prompts import ANSWER_DONE_SYSTEM, build_answer_done_message
from app.practice.sentences import split_sentences
from app.profiles.models import Profile

INTERVIEWER = Interviewer(
    id=1,
    name="Sarah",
    title="Engineering Manager",
    company="Acme",
    position="Backend Developer",
    style="challenging",
    created_at="",
    updated_at="",
)


def test_first_message_announces_the_candidate_and_opens_the_interview():
    messages = build_interviewer_messages((), question_count=5)

    assert len(messages) == 1
    assert messages[0]["role"] == "user"
    assert messages[0]["content"].startswith(JOINED_MESSAGE)
    assert "Open the interview" in messages[0]["content"]


def test_history_alternates_interviewer_as_assistant_and_candidate_as_user():
    history = (
        ("interviewer", "Hello, how are you?"),
        ("candidate", "Fine, thanks."),
        ("interviewer", "Tell me about yourself."),
        ("candidate", ""),
    )

    messages = build_interviewer_messages(history, question_count=5)

    assert [m["role"] for m in messages] == ["user", "assistant", "user", "assistant", "user"]
    assert messages[2]["content"] == "Fine, thanks."
    assert messages[-1]["content"].startswith(SILENT_MESSAGE)
    assert "Turn 2 of about 5" in messages[-1]["content"]


def test_trailing_interviewer_turn_gets_a_silent_candidate_reply():
    messages = build_interviewer_messages((("interviewer", "Hi"),), question_count=5)

    assert messages[-1]["role"] == "user"
    assert messages[-1]["content"].startswith(SILENT_MESSAGE)


def test_stage_notes_move_from_questions_to_candidate_questions_to_closing():
    assert "Experience and skills" in stage_note(3, question_count=5)
    assert "any questions" in stage_note(6, question_count=5)
    assert END_MARKER in stage_note(7, question_count=5)
    assert "Close the interview now" in stage_note(9, question_count=5)


def test_main_turns_cover_candidate_availability_experience_then_roleplay():
    notes = [stage_note(turn, question_count=8) for turn in range(1, 9)]

    assert "About the candidate" in notes[0]
    assert "Availability and flexibility" in notes[2]
    assert "Experience and skills" in notes[4]
    assert ROLEPLAY_START in notes[5]
    assert ROLEPLAY_CONTINUE in notes[6]
    assert ROLEPLAY_END in notes[7]


def test_short_interview_still_gets_a_roleplay_with_a_clear_end():
    notes = [stage_note(turn, question_count=3) for turn in range(1, 4)]

    assert "About the candidate" in notes[0]
    assert ROLEPLAY_START in notes[1]
    assert ROLEPLAY_END in notes[2]


def test_interviewer_is_a_work_and_travel_employer_who_keeps_english_clear():
    assert "Work and Travel" in INTERVIEWER_INSTRUCTIONS
    assert "role-play" in INTERVIEWER_INSTRUCTIONS
    assert "Do not correct the candidate's English" in INTERVIEWER_INSTRUCTIONS
    assert "rephrase it in simpler words" in INTERVIEWER_INSTRUCTIONS


def test_system_contains_role_style_and_optional_cv():
    candidate = Profile(id=2, name="Me", cv="5 years Python", created_at="", updated_at="")

    with_cv = "".join(block["text"] for block in build_interviewer_system(INTERVIEWER, candidate))
    without_cv = "".join(block["text"] for block in build_interviewer_system(INTERVIEWER, None))

    assert "<your_name>\nSarah\n</your_name>" in with_cv
    assert "push back on vague answers" in with_cv
    assert "5 years Python" in with_cv
    assert "have not seen the candidate's CV" in without_cv
    assert "<company_info>" not in without_cv


def test_split_sentences_keeps_unfinished_text():
    sentences, rest = split_sentences("Thanks for joining us today. So tell me")

    assert sentences == ("Thanks for joining us today.",)
    assert rest == "So tell me"


def test_split_sentences_merges_very_short_sentences():
    sentences, rest = split_sentences("Hi. Great to meet you today! How")

    assert sentences == ("Hi. Great to meet you today!",)
    assert rest == "How"


def test_split_sentences_without_boundary_returns_everything_as_rest():
    assert split_sentences("Goodbye.[END]") == ((), "Goodbye.[END]")


def test_interviewer_lets_the_moment_set_turn_length_instead_of_a_count():
    assert "one to four sentences" not in INTERVIEWER_INSTRUCTIONS
    assert "in a sentence or two" not in INTERVIEWER_INSTRUCTIONS
    assert "Let the moment set the length" in INTERVIEWER_INSTRUCTIONS
    assert "never pad" in INTERVIEWER_INSTRUCTIONS


def test_answer_done_check_sees_question_and_partial_answer():
    message = build_answer_done_message("Tell me about yourself.", "Well I")

    assert "<interviewer>\nTell me about yourself.\n</interviewer>" in message
    assert "<candidate_so_far>\nWell I\n</candidate_so_far>" in message
    assert "DONE or WAIT" in ANSWER_DONE_SYSTEM


def test_interviewer_answers_when_the_candidate_asks_back():
    assert "How about you?" in INTERVIEWER_INSTRUCTIONS
