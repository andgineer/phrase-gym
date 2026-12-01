import base64
import binascii

from phrase_gym.contracts.import_contracts import PhrasePackage
from phrase_gym.contracts.reference_wav import validate_wav

MAX_BATCH_REFERENCE_BYTES = 9 * 1024 * 1024


class ImportConflictError(ValueError):
    pass


def decode_references(package: PhrasePackage, audio: dict[str, str]) -> dict[str, bytes]:
    expected = {phrase.item_id for _, phrase in package.phrases()}
    if set(audio) != expected:
        missing = sorted(expected - set(audio))
        extra = sorted(set(audio) - expected)
        raise ImportConflictError(
            f"Reference items do not match: missing={missing}, extra={extra}",
        )
    decoded: dict[str, bytes] = {}
    total = 0
    for item, value in audio.items():
        decoded[item] = decode_reference(item, value)
        total += len(decoded[item])
        if total > MAX_BATCH_REFERENCE_BYTES:
            raise ImportConflictError(
                f"phrases.{item}: references exceed the 9 MiB batch audio budget; "
                "split the package into smaller packages",
            )
    return decoded


def decode_reference(item: str, value: str) -> bytes:
    try:
        raw = base64.b64decode(value, validate=True)
        validate_wav(raw)
        return raw
    except (ValueError, binascii.Error) as error:
        raise ImportConflictError(f"phrases.{item}: invalid reference audio: {error}") from error
