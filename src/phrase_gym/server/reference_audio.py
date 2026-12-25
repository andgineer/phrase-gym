import base64
import binascii
from collections.abc import Iterable, Mapping, Sequence

from phrase_gym.contracts.reference_wav import validate_wav

MAX_BATCH_REFERENCE_BYTES = 9 * 1024 * 1024


class ImportConflictError(ValueError):
    pass


def _pairs(references: Mapping[str, Iterable[str]]) -> set[tuple[str, str]]:
    return {(item, sentence) for item, sentences in references.items() for sentence in sentences}


def _named(pairs: set[tuple[str, str]]) -> set[str]:
    return {f"{item}.{sentence}" for item, sentence in pairs}


def decode_references(
    sentences: Mapping[str, Sequence[str]],
    audio: Mapping[str, Mapping[str, str]],
) -> dict[str, dict[str, bytes]]:
    """Decoded audio for every sentence of every item; each sentence needs its own reference."""
    expected, supplied = _pairs(sentences), _pairs(audio)
    if supplied != expected or set(audio) != set(sentences):
        raise ImportConflictError(
            "References do not match the sentences: "
            f"missing={sorted(_named(expected - supplied))}, "
            f"extra={sorted(_named(supplied - expected) | (set(audio) - set(sentences)))}",
        )
    decoded: dict[str, dict[str, bytes]] = {}
    total = 0
    for item, values in audio.items():
        decoded[item] = {}
        for sentence, value in values.items():
            raw = _decode(f"{item}.{sentence}", value)
            decoded[item][sentence] = raw
            total += len(raw)
            if total > MAX_BATCH_REFERENCE_BYTES:
                raise ImportConflictError(
                    f"phrases.{item}.{sentence}: references exceed the 9 MiB batch audio budget; "
                    "split the package into smaller packages",
                )
    return decoded


def _decode(name: str, value: str) -> bytes:
    try:
        raw = base64.b64decode(value, validate=True)
        validate_wav(raw)
        return raw
    except (ValueError, binascii.Error) as error:
        raise ImportConflictError(f"phrases.{name}: invalid reference audio: {error}") from error
