import asyncio
import json
from copy import deepcopy
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, Mock

from phrase_gym.coach.card_checks import card_problems
from phrase_gym.coach.preparation import Cli, prepare_card
from phrase_gym.contracts.coach_contracts import CoachWork


def test_a_competing_expression_finding_drives_revision_without_a_mechanical_rejection(
    tmp_path: Path,
) -> None:
    work = CoachWork(
        package_id="coach-remind",
        text="remind",
        learning_language="en",
        native_language="ru",
        translation=False,
    )
    draft: dict[str, Any] = {
        "outcome": "ready",
        "reason": "",
        "target": "remind",
        "correction": None,
        "card": {
            "explanation": "**remind** (verb): make someone remember. Compare **remember**.",
            "sentences": [
                {
                    "text": "Please remind me to call Ana tonight.",
                    "hidden": [{"text": "remind", "occurrence": None}],
                    "meaning": "help me not forget",
                    "situation": None,
                    "partner_line": None,
                    "hints": ["rem... / remember", "rem... / birthday"],
                    "easier": [
                        {"hidden": [{"text": "ind", "occurrence": None}], "hints": ["6 letters"]}
                    ],
                },
                {
                    "text": "Will you remind Alex about the key?",
                    "hidden": [{"text": "remind", "occurrence": None}],
                    "meaning": "make sure he keeps it in mind",
                    "situation": None,
                    "partner_line": None,
                    "hints": ["rem... / to bring it"],
                    "easier": [
                        {"hidden": [{"text": "ind", "occurrence": None}], "hints": ["6 letters"]}
                    ],
                },
            ],
            "usage_contexts": ["helping someone not forget"],
            "detailed_explanation": None,
        },
    }
    assert card_problems(draft, work.package_id, work.text, work.learning_language) == []
    finding = {
        "field": "sentences.0.hints.0",
        "problem": "The hint supplies remember, the expression contrasted with remind.",
        "correction": "Use rem... / to lock the door, a frame pointing to remind.",
    }
    revised = deepcopy(draft)
    revised["card"]["sentences"][0]["hints"][0] = "rem... / to lock the door"
    cli = Mock(spec=Cli)
    cli.ask = AsyncMock(
        side_effect=[draft, {"findings": [finding]}, revised, {"findings": []}],
    )

    result = asyncio.run(prepare_card(work, cli, tmp_path))

    calls = cli.ask.call_args_list
    assert [call.args[1] for call in calls] == ["prepare", "review", "revise", "review-2"]
    review_prompt = calls[1].args[2]
    fronts = review_prompt.split("<fronts>")[1].split("</fronts>")[0]
    assert "Please __________ me to call Ana tonight." in fronts
    assert "remind" not in fronts
    revision_prompt = calls[2].args[2]
    review_payload = revision_prompt.split("<review_findings>")[1].split("</review_findings>")[0]
    automatic_payload = revision_prompt.split("<automatic_check_findings>")[1].split(
        "</automatic_check_findings>"
    )[0]
    assert json.loads(review_payload) == [finding]
    assert json.loads(automatic_payload) == []
    final_review = calls[3].args[2].split("<draft_card>")[1].split("</draft_card>")[0]
    assert json.loads(final_review) == revised
    assert result.phrase.sentences[0].hints == ["rem... / to lock the door", "rem... / birthday"]
