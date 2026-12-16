"""Akan metni seslendirilecek cümlelere böler."""

import re

# Cümle sonu noktalaması ve ardından gelen boşluk.
_SENTENCE_END = re.compile(r"(?<=[.!?])[\"')\]]*\s+")
# Çok kısa parçalar ("Hi." gibi) bir sonrakiyle birlikte seslendirilir.
MIN_SENTENCE_CHARS = 12


def split_sentences(buffer: str) -> tuple[tuple[str, ...], str]:
    """Tamamlanmış cümleleri ve henüz bitmemiş kalan metni döndürür."""
    sentences: list[str] = []
    pending = ""
    start = 0
    for match in _SENTENCE_END.finditer(buffer):
        pending = f"{pending} {buffer[start:match.start()].strip()}".strip()
        start = match.end()
        if len(pending) >= MIN_SENTENCE_CHARS:
            sentences.append(pending)
            pending = ""
    remainder = f"{pending} {buffer[start:]}".strip() if pending else buffer[start:]
    return tuple(sentences), remainder
