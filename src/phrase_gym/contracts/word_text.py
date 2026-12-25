from unicodedata import category, normalize


def is_mark(character: str) -> bool:
    return category(character).startswith("M")


def _is_word_character(character: str) -> bool:
    return character == "_" or character.isalnum()


def marks_as_letters(text: str) -> str:
    """The same text for word patterns, which would otherwise break a word at a combining mark."""
    shown: list[str] = []
    for character in text:
        joined = is_mark(character) and shown and _is_word_character(shown[-1])
        shown.append("a" if joined else character)
    return "".join(shown)


def folded(text: str) -> str:
    """One spelling for text that differs only in case or in how its accents are encoded."""
    return normalize("NFC", normalize("NFD", text).casefold())
