# Progressive practice and speech mirroring

Build two useful outcomes into the same short session. The learner remembers a word,
construction or chunk and can mirror a natural recording of the exact sentence they say.
Conversation, timed production and training for automatic use stay outside Phrase Gym.

Follow the [delivery ladder](implementation-plan.md), one checkpoint per request. The
[content decision](../decision-targeted-drilling.md) owns the teaching examples and review
standard. The [trainer](../decision-core-trainer.md) owns progression, ratings and allowances.
Use the [fresh bank](../architecture.md#releases-and-data-compatibility) throughout.
Apply the [Coach measurement rules](../coach-measurement.md) at the first checkpoint
that changes prompts, model inputs or interpretation of real answers, even before 1.4.

## 1.1 — Make a spoken response and its reference agree

Start with one complete path from an external import to a recorded review. Use a small
authored lesson, including two different sentences for **at the latest**. Give each its
own stable identity, complete text, target spans, meaning, clue and reference. Keep one
learning item, one Library entry and one FSRS schedule for the two sentences.

- Replace the phrase-wide cue and reference pairing in the Python contract, storage,
  publication and practice views. Generate the client contract. Derive every front from
  its own answer. Support separate spans from the outset. Reject empty, overlapping,
  out-of-range or inconsistent spans and missing, duplicate or misassigned reference IDs.
  A bad member leaves the entire package unpublished. Retries remain idempotent.
- Carry the selected sentence through the retained Vue card, reveal, capture, history,
  reload, delayed upload and comparison. Remove cue and hint cycling. Keep the existing
  [audio behavior](../decision-recording-and-comparison.md#observable-behavior) and rating
  dock. Adapt the existing Coach producer to the same contract. Until it can prepare
  variants, use only an exercise derived from its voiced text.
- Include Library search, details, lesson moves, deletion, backup and audio integrity
  checks. Keep each take with its original sentence and support even after another
  sentence appears. Isolate the new bank from earlier browser state and pending uploads.

**Accept when** the two examples count once, a later review can show the other sentence,
and each masked response reconstructs its own displayed and submitted speech text exactly.
In both muted browser engines, exercise both autoplay settings, Ref, Mine, Compare,
back-side retakes, navigation and retry. Prove which media played and in which order.
Verify safe refusal of an old database and no writes to it. Update the import guide and
its example with the contract. This checkpoint proves alignment and ownership only.

## 1.2 — Teach before grading

Implement [Discover, Reconstruct, Recall and Retain](../decision-core-trainer.md#new-phrases)
in Daily, Extra and item-specific Practice. Keep presentation selection separate from
FSRS. Persist progress and the active exercise so returning to a tab, retrying a request
or resuming on another device cannot change the puzzle or expose a different answer.

**Accept when** a new item can be heard, mirrored and reconstructed without a rating,
then recalled for its first grade. Exercise one-item and mixed sessions, interruption,
Skip, a new day, repeated Again, a successful return in a second context and early
Practice. Prove that study, partial answers and repeated takes never create a grade,
inflate completion counts or exhaust extra slots. Check the unchanged four interval
previews against the actual FSRS result, including after a same-day grade.

## 1.3 — Make the cloze a varied, solvable puzzle

Use the [three learning objectives](../decision-targeted-drilling.md#learning-objectives)
in an authored lesson. Select masks and clues automatically by stage. Exercise both a
single excellent clue and several comparable alternatives. Verify the lesson works with
Coach stopped.

**Accept when** these cases work end to end in both browsers.

- German A1 **der Schlüssel** has Russian support, a familiar frame and the article.
  A case change has an explicit teaching purpose.
- **Neither … nor** can hide one connector during reconstruction and both during recall.
  **Suggest taking** retains the base words when the task is to apply the construction.
- An English B2+ chunk alternates content words, connecting words and a whole-chunk gap
  with an identifying clue. A single-clue card needs no filler alternative.
- Controlled choices exercise all eligible variants, avoid an immediate repeat where
  possible and never draw support from another sentence or difficulty level. Each
  reveal restores the identical sentence. Repeated misses change the support.

## 1.4 — Prepare useful material through Coach and external agents

Before changing prompts or interpreting provider answers, read the [Coach quality
decision](../decision-coach-quality.md) and plan [held-out measurements](../coach-measurement.md).
Include ambiguous English openers, long incidental targets, idioms, separate senses,
German nouns, split constructions, corrections, rejection controls and the existing
Serbian language boundary. Keep learner data and recordings out of provider payloads.

- Apply the same authoring standard to Coach and the external guide. Choose the objective
  before writing examples. Prepare each reference from the final complete spoken text.
  Keep basic wording practice honest where a route cannot establish a sense.
- Exercise the relevant real providers under the existing bounds. Inspect every result,
  including omissions and failures. Have the fresh reviewer try the fronts blind before
  judging the completed sentences, support and likely competing answers. Record actual
  model, effort, coverage and quality separately from mechanical validation.
- Verify a failed synthesis publishes no partial item and retry cannot duplicate a
  schedule. Update learner instructions and screenshots for the shipped interaction.

**Accept when** the reviewer can identify what each exercise asks the learner to retrieve,
weak or misleading examples are corrected or withheld, and every accepted variant can
be practised with its sentence’s reference. Report unavailable routes and unverified speech
quality explicitly. Software conformance alone cannot establish either.
