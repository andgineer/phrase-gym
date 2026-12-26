from pydantic import BaseModel, ConfigDict

from phrase_gym.contracts.word_text import folded

IDENTITY_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$"


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def distinct(values: list[str], label: str) -> list[str]:
    if any(not value.strip() for value in values):
        raise ValueError(f"{label} cannot be empty")
    if len(values) != len({folded(value) for value in values}):
        raise ValueError(f"{label} must be distinct")
    return values
