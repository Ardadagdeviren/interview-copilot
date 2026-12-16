from app.llm.prompts import (
    QUESTION_SYSTEM,
    natural_speech_key,
    build_answer_system,
    build_answer_user_message,
    build_translate_user_message,
)
from app.profiles.models import Profile


def _profile(**overrides):
    base = dict(id=1, name="P", cv="CV metni", created_at="", updated_at="")
    return Profile(**{**base, **overrides})


def test_system_puts_cached_profile_after_instructions():
    system = build_answer_system(_profile(projects="Proje A"))

    assert "cache_control" not in system[0]
    assert system[1]["cache_control"] == {"type": "ephemeral"}
    assert "<cv>\nCV metni\n</cv>" in system[1]["text"]
    assert "<projects>\nProje A\n</projects>" in system[1]["text"]


def test_system_omits_empty_profile_sections():
    text = build_answer_system(_profile())[1]["text"]

    assert "<job_posting>" not in text
    assert "<company_info>" not in text


def test_answer_message_labels_roles_in_order():
    message = build_answer_user_message((("them", "Why us?"), ("me", "Because")), "medium")

    assert "Interviewer: Why us?\nCandidate: Because" in message


def test_answer_message_changes_guidance_with_level():
    history = (("them", "Why us?"),)

    easy = build_answer_user_message(history, "easy")
    hard = build_answer_user_message(history, "hard")

    assert "eight to twelve" in hard
    assert easy != hard


def test_easy_level_fits_length_to_question_instead_of_fixed_count():
    easy = build_answer_user_message((("them", "Are you available Monday?"),), "easy")

    assert "three or four" not in easy
    assert "as short as the question allows" in easy
    assert "a single sentence" in easy



def test_easy_level_asks_for_plain_words_a_learner_can_read_aloud():
    easy = build_answer_user_message((("them", "Why us?"),), "easy")

    assert "most common words" in easy
    assert "at most twelve words" in easy
    assert "no idioms" in easy


def test_answer_message_labels_earlier_suggestions():
    message = build_answer_user_message(
        (("them", "Tell me about you."), ("suggested", "I was a waiter."), ("them", "Why us?")),
        "easy",
    )

    assert "Suggested answer (shown to the candidate): I was a waiter." in message


def test_answer_rules_keep_the_thread_and_avoid_repeating_points():
    instructions = build_answer_system(_profile())[0]["text"]

    assert "Do not repeat a background point" in instructions
    assert "earlier suggested answers" in instructions


def test_answer_rules_allow_small_embellishments_but_keep_core_facts():
    instructions = build_answer_system(_profile())[0]["text"]

    assert "small, plausible details" in instructions
    assert "please the interviewer" in instructions
    assert "Never contradict the background" in instructions
    assert "instead of inventing experience" not in instructions


def test_medium_level_fits_length_to_question_with_clear_everyday_language():
    medium = build_answer_user_message((("them", "Why us?"),), "medium")

    assert "as short as the question allows" in medium
    assert "four sentences at most" in medium
    assert "at most eighteen words" in medium
    assert "only when the question calls for it" in medium


def test_answer_is_plain_prose_without_bullets():
    instructions = build_answer_system(_profile())[0]["text"]
    levels = [build_answer_user_message((("them", "Hi?"),), level) for level in ("easy", "medium", "hard")]

    assert "Output only the answer itself as plain prose: no bullet points" in instructions
    assert "---" not in instructions
    assert all("bullet" not in message.lower() for message in levels)


def test_medium_level_sounds_like_a_real_person_talking():
    medium = build_answer_user_message((("them", "Why us?"),), "medium")

    assert "like a real person talking" in medium
    assert "contractions" in medium
    assert "no corporate buzzwords" in medium
    assert "Do not repeat the question back" in medium


def test_hard_level_stays_detailed_but_sounds_like_an_expert_talking():
    hard = build_answer_user_message((("them", "Why us?"),), "hard")

    assert "eight to twelve" in hard
    assert "like an experienced professional talking" in hard
    assert "contractions" in hard
    assert "no corporate buzzwords" in hard
    assert "do not repeat the question back" in hard

def test_translate_message_includes_context_only_when_present():
    assert "<context>" not in build_translate_user_message("Hi", ())
    with_context = build_translate_user_message("there", ("Hi",))
    assert "<context>\nHi\n</context>" in with_context
    assert "<segment>\nthere\n</segment>" in with_context


def test_question_check_asks_for_a_yes_or_no_verdict():
    assert "Reply with YES or NO only" in QUESTION_SYSTEM
    assert "expected to answer now" in QUESTION_SYSTEM


def test_natural_speech_adds_fillers_pauses_and_slips_only_when_enabled():
    history = (("them", "Why us?"),)

    plain = build_answer_user_message(history, "medium")
    natural = build_answer_user_message(history, "medium", natural_speech="medium")

    assert "disfluencies" not in plain
    assert "disfluencies" in natural
    assert "every answer" in natural
    assert "self-correction" in natural
    assert natural.startswith(plain)


def test_natural_speech_levels_scale_how_often_disfluencies_appear():
    history = (("them", "Why us?"),)

    light, medium, heavy = (
        build_answer_user_message(history, "easy", natural_speech=level)
        for level in ("light", "medium", "heavy")
    )

    assert "one or two" in light
    assert "no self-corrections or slips" in light
    assert "about one every two sentences" in medium
    assert "almost every sentence" in heavy
    assert "at least one self-correction" in heavy


def test_light_level_adds_a_self_correction_to_every_other_answer():
    assert [natural_speech_key("light", index) for index in range(4)] == [
        "light_with_correction",
        "light",
        "light_with_correction",
        "light",
    ]
    assert natural_speech_key("medium", 1) == "medium"
    assert natural_speech_key("heavy", 0) == "heavy"


def test_light_with_correction_asks_for_exactly_one_self_correction():
    message = build_answer_user_message(
        (("them", "Why us?"),), "easy", natural_speech="light_with_correction"
    )

    assert "only one or two fillers or pauses" in message
    assert "exactly one quick self-correction" in message


def test_answer_message_labels_other_candidate():
    from app.llm.prompts import build_answer_user_message

    message = build_answer_user_message(
        (("them", "[to Mehmet Özgür] Why Seaside?"), ("partner", "I love the sea.")), "medium"
    )

    assert "Interviewer: [to Mehmet Özgür] Why Seaside?" in message
    assert "Other candidate (interviewed together with the candidate): I love the sea." in message


def test_answer_rules_ask_how_are_you_back():
    system = build_answer_system(_profile())

    assert "How about you?" in system[0]["text"]
    assert "never after a real interview question" in system[0]["text"]


def test_question_check_counts_how_are_you_as_a_question():
    assert "How are you?" in QUESTION_SYSTEM
