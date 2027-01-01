# Phrase Gym refactoring plan

Two batches: first the bugs a learner can notice, then the duplicated code. Start with the
first remaining batch unless the request names one. The [product ladder](implementation-plan.md)
keeps its own order. The [rationale](../decision-refactoring.md) holds the lasting rules and
what to leave alone.

## Delivery

- Each batch is one deliverable under the [orchestration handout](orchestration-handout.md):
  one implementer, one independent review, one [full gate](../../AGENTS.md#done-gate), one
  commit on main and one CI verification. Finish batch 1, including CI, before batch 2.
- Write the named test first and see it fail for each bug in batch 1, except where the item
  says otherwise. Add no further test matrix.
- Remove a finished batch from this file in its own commit. Delete the file with the last one.
- Deployment is not included.

## Batch 1. Fix the bugs

### 1.1 Turn the microphone off when practice ends

`usePracticeSession.ts`, `App.vue`. On desktop the input stays open between cards on purpose.
When the displayed card becomes null (last card graded, card closed or its phrase deleted),
call `capture.release()` after the final take is retained. Keep the input between cards and
the [touch behavior](../decision-recording-and-comparison.md#browser-constraints).

**Test:** grading the last card ends the input track. Grading a card with a next one keeps it live.

### 1.2 Finish the recording before Retry advances

`App.vue` sends Retry straight to `practice.retry`, bypassing the session. Add `session.retry()`
that shares the guard and `settleMedia()` with `complete()`, then resends the same pending
completion. Disable the Retry button in `StudyCard.vue` while the microphone is being requested
or the take is being processed.

**Test:** fail a grade on the last card, record again, press Retry. The take is retained for its
own sentence before the request goes out, recording has stopped and the completion ID is unchanged.

### 1.3 Save only the settings that changed

Today the client sends the whole document, so an old copy on one device undoes another device's
changes, and a reversal made during a save is dropped.

- **Server** (`api/settings.py`, `settings.py`, `contracts.py`): replace `PUT /api/settings` with
  `PATCH`. Inside one write transaction apply the submitted fields to the stored settings, merge
  `translation` per language, validate the combined result and return it. An explicit null still
  clears the weekly target. Unknown fields stay rejected. Derive the partial contract from
  `Settings` instead of maintaining a second field list.
- **Client** (`useSettingsAutosave.ts`, `useSettings.ts`): send the difference between the draft
  and the last acknowledged settings. When a save finishes, compare the draft with the answer and
  send any remaining difference. Apply the answer to fields without a newer edit. After a failure
  keep the edit and send it with the next one, without an automatic retry loop.
- A full document is still a valid partial one, so existing test callers change only the method.
  Regenerate the API types. Update the command in `coach-speech.md` and record the rule in
  [Stored reads and Sync](../decision-online-only.md#stored-reads-and-sync).
- Add no settings request and no refresh of the open editor on Sync.

**Tests:** off → on → off during a held save ends off on the server. Two clients holding the same
old copy change different fields and both changes survive. Two translation choices for different
languages also survive. A change that would leave both daily limits at zero is refused.

### 1.4 Keep text typed while Coach is sending

`CoachPage.vue`. `send()` compares the draft with itself after the answer and always clears it.
Capture the sent text before the request and pass that to `settled()`. Let `settled()` alone
decide whether to clear the replacement. Keep the
[request identity](../architecture.md#coach-request-lifetime).

**Test:** with a held answer, newly typed text survives. An unchanged draft is cleared.

### 1.5 Forget an empty recording

`useCapture.ts`, `takeTransfers.ts`. A take with no audio is stored as pending, and the server
refuses it later. Delete its journal entry and release its lock instead. Keep the immediate
“No audio was captured” message.

**Test:** an empty take leaves no journal entry, no upload request and no later refusal notice.

### 1.6 Read each list from one snapshot

Use `Database.snapshot()` instead of `read()` in `LibraryService.phrases`,
`LibraryService.phrase` and `CoachResults.inbox`. The existing suites cover the results; add no
race test.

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
