# Phrase Gym implementation ladder

**Finish line.** Open Phrase Gym with the rebuilt library. Learn an expression, solve a
cloze, say the whole sentence, then compare your recording with that exact sentence.
On a later day, recall the expression in another situation. Adding a word in Coach
or importing a lesson gives you the same experience.

Work down the numbered steps. For “implement the next step”, do the first remaining
one. For “implement the ladder”, continue through the last step. Each step includes
its tests and the [repository checks](../../AGENTS.md#done-gate). Remove completed
steps. Use the real app throughout.

**Keep unchanged** the Vue layout, microphone, recording history, Ref / Mine / Compare,
both autoplay modes, FSRS algorithm and **Again / Hard / Good / Easy** buttons with
their interval previews. Grade memory only. The learner can mirror pitch, stress,
rhythm and intonation as often as they like. Keep the [playback sequence](../decision-recording-and-comparison.md#observable-behavior)
for both settings.

## 1. Save the local evidence and keys

Follow [the local files plan](persist-local-files.md). It waits for the learner's
confirmation of what to archive and for the learner to save the keys.

**Finish** with the archive verified by a test extraction and named in the Coach
quality decision.

## 2. Restore a backup with one command

Follow [the restore plan](restore-backup.md).

**Finish** when a real nightly backup has been restored and practised from, without
touching the live library.

## 3. Reduce server calls

Follow [the server calls plan](reduce-server-calls.md) in its own order. Offline
practice builds on the result.

**Finish** with the measured request targets met and guarded by browser tests.

## 4. Set the level of each language

Follow [the language level plan](language-level.md).

**Finish** when a level changed in Settings reaches the next card Coach prepares.

## 5. Show library progress and practice history

Follow [the library progress plan](library-progress.md).

**Finish** when its acceptance checks pass: earlier days can be browsed and lesson
counts match the phrases they open.

## 6. Practise offline

Follow [the offline practice plan](offline-practice.md). Settle its open questions
with the learner, then run its iPhone trial. Replace the
[online-only decision](../decision-online-only.md) before writing production code.

**Finish** with a downloaded session practised, recorded and graded without a
connection, then delivered to the server exactly once.

## 7. Highlight pronunciation errors

Follow [the pronunciation plan](pronunciation-error-visualization.md), starting with
its English feasibility trial. Build the optional check only if the trial supports it.

**Finish** with the working check, or with a recorded recommendation to stop.

## Standing authorization for the local English demo

Routine inspection of supplied external-AI material, local English preparation and
synthesis, and German and Serbian preparation and Piper synthesis remain authorized.
Use the existing login, voice cache and [provider rules](../architecture.md#coach-provider-selection).
No repeated budget, temporary authentication workspace or login approval is needed.
Follow the [privacy rules](../architecture.md#local-access-and-privacy) and
[Coach measurements](../coach-measurement.md) from the first model change. Keep
sources read-only, learner data and recordings out of provider requests, and retries
bounded. Use free or subscription access only.
