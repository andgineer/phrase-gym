# Phrase Gym refactoring plan

Use this plan when asked to implement the refactoring. Start with the first remaining
stage unless the request names one. The [product ladder](implementation-plan.md)
keeps its own order. Read the [rationale](../decision-refactoring.md) for the
failure cases, intended boundaries and exclusions.

## Delivery rule for every stage

1. Read [AGENTS.md](../../AGENTS.md) and the relevant decisions. Follow the
   [orchestration handout](orchestration-handout.md) with this stage as the assignment.
   Check main and preserve unrelated edits. Inspect Actions for the remote HEAD before edits.
2. Reproduce the case with a focused test, implement just this stage and obtain
   independent review. Resolve findings and rerun affected checks. For browser
   behavior use the built client and real server, silent contexts and deterministic
   barriers. Follow the browser startup precautions. Fake external boundaries.
3. Remove only the completed stage from this plan in the same commit. Keep remaining
   numbers stable. With the last stage remove the plan and retain the rationale.
   Run the [full gate](../../AGENTS.md#done-gate) in order, `uv run inv pre` then
   `uv run inv test`. Inspect both results before committing.
4. Commit this stage separately on main and push to origin/main. **Wait for every
   workflow on the exact pushed SHA to pass before starting another stage.**
   Inspect failures, fix them within the stage, repeat the gate and push, then
   verify the new SHA. Missing, cancelled or inaccessible checks block progression.
5. Report the stage, commit, local results, CI links and outcomes, and any outstanding
   device checks. Stop after one stage unless asked for more. No release or deployment.

## 1. Make the practice session own card transitions

Work in `App.vue`, `StudyCard.vue`, `usePracticeSession.ts` and `usePractice.ts`.
Use one displayed-card selection for rendering, capture and replay. Route a new
completion and Retry through the same session guard. Settle media before advancing,
check the view token again and reuse the pending completion ID and outcome on Retry.
Block Retry during microphone acquisition or finalization. Release input on every
exit from practice, including automatic exhaustion and deletion. Keep desktop input
between cards and preserve [touch and autoplay behavior](../decision-recording-and-comparison.md).

**Prove** a failed grade followed by recording and Retry retains the final bytes
on the original sentence before the retry request. Cover a next card and a last
card, a pending permission request, normal last grade, phrase deletion and browsing
history. Assert recorder state and track lifetime separately.

## 2. Finish each recording safely

In `useCapture.ts`, `takeTransfers.ts` and the journal helpers, release the take's
lock on every terminal path after writes settle. Keep a nonempty checkpoint
recoverable if the final write fails. Report a local failure and keep the card
available when an attempted advance cannot retain its take. Allow deliberate silent
practice afterward. Remove empty capture placeholders without queuing an upload.

**Prove** a failed final write after a successful checkpoint allows recovery
while the original tab remains open. Verify one incomplete upload, no duplicate,
no recovery of a live recording, and no pending entry, POST or refusal for zero bytes.
Extend `recording-save-status.spec.ts` and the session tests.

## 3. Preserve the latest settings edit through save and Sync

In `useSettingsAutosave.ts`, `useSettings.ts` and `SettingsPanel.vue`, serialize
saves and compare the latest edit with the acknowledged document. Refresh the
mounted editor through the existing [Sync path](../decision-online-only.md#stored-reads-and-sync).
Reuse the shared settings read. Protect newer, unsaved and failed edits from late
refreshes. Loading server state must never trigger a save.

**Prove** off → on → off across a held PUT sends on then off and reloads off.
With Settings open, change a limit from a second client, Sync, edit another field
and reload. Both edits must survive. Cover a delayed refresh racing a local edit
and a failed save. Check that Sync adds no duplicate settings GET.

## 4. Preserve Coach drafts during submission

Read the [Coach quality decision](../decision-coach-quality.md). In `CoachPage.vue`
and `useCoachSubmission.ts`, bind Send and Retry to the submitted text, destination
and replacement identity. On success clear only the matching draft and replacement.
Keep [request identity and retry semantics](../architecture.md#coach-request-lifetime).

**Prove** with a held response that new text survives and choosing another failed
request with identical text preserves its replacement ID. An unchanged send clears
normally. After a lost response, explicit Retry reuses the frozen request and original ID.

## 5. Read each Library page and Coach inbox consistently

Read the [Coach quality decision](../decision-coach-quality.md). Use the existing
`Database.snapshot()` for the related queries in `LibraryService.phrases`,
`LibraryService.phrase` and `CoachResults.inbox`. Keep write transactions unchanged.

**Prove** with two SQLite connections in WAL mode and a controlled commit between
queries that deletion yields a coherent list or details response. A final Coach
rejection must yield either pending work or the notice. A subsequent read must
show the committed change. No sleep-based races.

## 6. Read the learning timezone once per scheduling operation

Trace `phrase_counts.py`, `lesson_choices.py` and `practice_selection.py` into
`scheduling.py`. Resolve the zone from settings once within the read snapshot or
write transaction and pass it to date calculations in loops. Update all callers.
Preserve FSRS, learning-day boundaries, filters and ordering.

**Prove** with SQL tracing that increasing studied rows at fixed lesson count
does not increase settings SELECTs for summaries, lesson choices or selection.
Compare due counts and chosen cards across midnight, DST and a timezone change
between operations. Use query counts for the regression assertion.

## 7. Share verified speech model installation

Read [Coach quality](../decision-coach-quality.md) and [speech runtimes](../coach-speech.md).
Extract the common manifest, verification, staging and concurrent publication
logic from `qwen_model.py` and `styletts_model.py`. Supply model-specific pins,
paths, fetch function and diagnostics as data. Apply the stronger symlink checks
to both. Keep runtime setup, synthesis, Piper and installed cache paths unchanged.

**Prove** with parameterized temporary directories and fake downloads that both
models reuse valid caches, reject unexpected, missing, corrupt and symlinked
content, leave no partial installation on failure and verify a concurrent winner.

## 8. Share quota duration handling

Read [Coach quality](../decision-coach-quality.md) and the
[provider rules](../architecture.md#coach-provider-selection). Share the pure
relative reset parser and duration formatter in `coach/agents/ai_agent.py` and
`antigravity_errors.py`. Keep provider-specific classification, absolute reset
times, messages and fallback rules in their adapters.

**Prove** both adapters retain their diagnostics for missing reset times,
sub-minute waits and multi-day durations, including Antigravity's daily/weekly
boundary and subscription absolute times. Use synthetic CLI output.
