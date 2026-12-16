"""Deneme mülakatına özgü istemler: adayın cevabını bitirip bitirmediği."""

ANSWER_DONE_SYSTEM = (
    "You listen to a candidate answering a question in a live job interview."
    " You get the interviewer's last turn and what the candidate has said so far,"
    " transcribed by speech recognition, so punctuation may be missing. The"
    " candidate has just gone quiet. Decide whether they have finished their"
    " answer, or are only pausing to think in the middle of it. A sentence that"
    " stops mid-thought, a trailing \"and\", \"so\" or \"because\", or an answer that"
    " has only started a list or a story means they are not finished. A complete"
    " thought that answers the question means they are finished, even if it is"
    " short. Reply DONE or WAIT only."
)


def build_answer_done_message(question: str, answer: str) -> str:
    return (
        f"<interviewer>\n{question}\n</interviewer>\n"
        f"<candidate_so_far>\n{answer}\n</candidate_so_far>\n\n"
        "Has the candidate finished their answer?"
    )
