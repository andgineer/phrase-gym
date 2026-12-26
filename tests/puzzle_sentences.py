from typing import Any

from phrase_gym.contracts.languages import LearningLanguage
from phrase_gym.contracts.sentence_contracts import ImportSentence

KEY = "Wo ist der Schlüssel?"
FENCE = "I'm still on the fence about moving."
GRANTED = "Don't take it for granted."


def parts(*wording: str | dict[str, Any]) -> list[dict[str, Any]]:
    return [{"text": part} if isinstance(part, str) else part for part in wording]


def built(
    text: str, full: list[Any], hints: list[str], *easier: dict[str, Any], **beside: str
) -> ImportSentence:
    return ImportSentence.model_validate(
        {
            "sentence_id": "s1",
            "text": text,
            "hidden": parts(*full),
            "meaning": "the sense",
            "hints": hints,
            "easier": list(easier),
            **beside,
        }
    )


def shown(sentence: ImportSentence, language: LearningLanguage) -> str:
    return "; ".join(sentence.front_problems(language))


def easy(*wording: str | dict[str, Any], hint: str = "a fair clue") -> dict[str, Any]:
    return {"hidden": parts(*wording), "hints": [hint]}
