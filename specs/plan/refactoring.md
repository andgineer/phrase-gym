# Phrase Gym refactoring plan

One batch remains: remove the duplicated code. The [product ladder](implementation-plan.md)
keeps its own order. The [rationale](../decision-refactoring.md) holds the lasting rules and
what to leave alone.

## Delivery

- Batch 2 is one deliverable under the [orchestration handout](orchestration-handout.md):
  one implementer, one independent review, one [full gate](../../AGENTS.md#done-gate), one
  commit on main and one CI verification.
- Write the test named in 2.3 first and see it fail. Add no further test matrix.
- Delete this file in the batch's own commit.
- Deployment is not included.

## Batch 2. Remove the duplication

Behavior, messages, prompts, provider payloads and cache folders stay the same. Read
[Coach quality](../decision-coach-quality.md) first.

### 2.1 One installer for pinned voice models

Move the manifest reading, download, verification, staging and publication shared by
`qwen_model.py` and `styletts_model.py` into one module. Each voice keeps its repository,
revision, manifest, folder and display name as data. Apply the stricter StyleTTS symlink checks to
both. Combine the matching cases of `test_qwen_assets.py` and `test_styletts_assets.py` into one
parameterized suite. Leave the speech runtime installers and Piper alone.

### 2.2 One home for CLI error reading

Split `coach/agents/ai_agent.py`: running a CLI stays, interpreting its errors moves to a new
module. Share the safe file read, the first-match summary loop, the relative reset parser and the
duration format with `antigravity_errors.py`. Each provider keeps its own error patterns, advice,
absolute reset times and failure wording. Update importers and tests, with no re-exports. The
existing message tests must pass with only their imports changed.

### 2.3 Read the timezone once per operation

In `scheduling.py` let `effective_due`, `learning_day`, `next_day_start` and `graded_today` take
the zone instead of a connection. Callers resolve it once inside their transaction, so loops in
`phrase_counts.py`, `lesson_choices.py` and `practice_selection.py` stop reading settings per
phrase. Add no cache.

**Test:** the number of settings reads for lesson counts is the same with 2 and 20 studied phrases.
Existing scheduling tests cover day boundaries.
