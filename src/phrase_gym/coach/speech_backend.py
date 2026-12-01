from collections.abc import Awaitable, Callable
from typing import Protocol

from phrase_gym.contracts.languages import LearningLanguage

Speak = Callable[[str], Awaitable[bytes]]


class MissingVoiceError(RuntimeError):
    """No voice was provided for this learning language."""


class SpeechBackend(Protocol):
    async def provide_voice(self, language: LearningLanguage) -> Speak: ...
