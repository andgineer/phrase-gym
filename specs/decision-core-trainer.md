# Learning loop and observable evidence

Phrase Gym supports memory for useful language and [speech mirroring](decision-recording-and-comparison.md).
In scheduling, Library and [practice counts](decision-transfer-and-engagement.md), a
phrase means one [learning item](decision-targeted-drilling.md#learning-objectives).
FSRS chooses when the item returns. Practice chooses its sentence and puzzle.

## Phone-sized controls

Design practice controls for a mobile phone screen. Keep visible button labels short, preferably one clear word; use a familiar icon to convey the action when useful. Reference playback must identify the reference audio and remain distinguishable from the learner's recording. Choose compact wording rather than expanding labels into explanatory phrases; fuller accessible names can clarify the action without taking screen space.

Keep **Start**, the responsive practice card and the full-width microphone in their
usual positions. Show the selected clue with the puzzle. Keep **Reveal** on the front
and **Ref / Mine / Compare** on the back. The learner picks
neither the sentence nor the hint.
Keep the existing Anki-style **Again / Hard / Good / Easy** row with interval previews
exactly as it is on graded cards. Add no explanations, extra ratings or confirmation.
Keep **Previous card** and **Skip** navigation while card content scrolls.
The chevrons navigate through acknowledged completions in the current run using the usual card.
Cards with a saved grade show it highlighted in the disabled grading row. A skipped card shows
**Skipped without a grade** during this pass. Only Recall and Retain can be rated in history. A grade added there creates the first practice log
entry for that card and uses the ordinary allowance and scheduling rules. It leaves the current
card in place. The right chevron steps forward to the current card. Hints, history and explanations never move these controls. The **More actions** menu offers **Delete phrase…** on either side and **Recording history** after reveal. Escape or an outside tap closes it.

## New phrases

| Stage | Learner experience | Effect on memory scheduling |
|---|---|---|
| Discover | See the complete first example, highlighted target and any verified meaning. Listen, record and compare freely. | Ungraded |
| Reconstruct | Restore part of the expression with generous support. Reveal and mirror the same sentence. | Ungraded |
| Recall | Produce the target in a complete sentence with a fair identifying clue. | First explicit grade initializes FSRS |
| Retain | Recall on later scheduled visits across prepared situations. | Ordinary FSRS review |

Use **Continue** for the ungraded steps. Completing them records the next presentation
only. They do not count as new completions, successful retrievals or graded reviews.
Keep the same new item within its one allowance slot through its first rating. An item that
has begun continues at the step it reached, on a later day too, and takes a new slot before
an unmet one. Once shown in a session, an item stays in it through its rating or Skip even
if the learner chooses another lesson, moves the item or lowers a limit, so Start delivers
the counts it offers. The easier puzzle follows its full example directly, while the wording is
fresh. Interleave another eligible item before the first recall where possible. With only
one item, or in phrase-specific Practice, the recall follows at once, without a timer or an
invented failure. The first rating after study is an
initial scheduling judgment. Delayed retention is still unknown.

## Independent recall

1. Start with the clearest sentence, and keep it from the full example through the first
   rating. Select the [puzzle and hint](decision-targeted-drilling.md#puzzles-and-hints)
   automatically. A graded front requires the complete learning objective. Keep the
   answer, reference, saved takes, revealing titles and answer-side help hidden.
2. Invite the full spoken sentence. Recording is optional. Silent practice remains
   available. **Reveal** or stopping a completed front-side take restores that exact
   sentence, with the usual [playback rules](decision-recording-and-comparison.md#observable-behavior).
   Show short help, usage contexts and optional **More explanation** below the controls.
3. Rate the original retrieval of the target in context. Ignore pronunciation,
   incidental slips and later repetitions. A missed target is **Again**. **Hard**
   requires successful effortful recall. **Good** and **Easy** mean ordinary and
   effortless success. These are scheduling semantics only. Keep the buttons unchanged.
4. Allow unlimited mirroring before rating. An explicit rating advances immediately.
   **Skip** leaves the item ungraded. A recording failure, a replay or a natural
   alternative to an ambiguous cue never creates an automatic grade.

After successful recall, introduce a different prepared sentence on a later visit if
available, and keep rotating contexts. Help fades in this order: the full example, an easier
puzzle, the whole target in the studied sentence, then the whole target in another sentence.
The clue stays on every front, because without it the gap can fit several expressions.
After **Again**, restore support at the next due visit through a brief ungraded
reconstruction before full recall of the same sentence. The first miss returns to the missed
sentence, or to the clearest one with an easier puzzle when it has none. On repeated misses,
change the support each time: the clearest sentence, another easier puzzle or clue of it, or
another sentence. Library Practice of a studied item before it is due uses up neither that
help nor the change of sentence prepared for the due visit, unless its rating changes the
schedule. Treat persistent
ambiguity as a content defect. Never force repeated guessing, launch a provider
automatically or promote a partial solution to successful recall. Keep a single graded opportunity per scheduled visit.

## Scheduling choices

Use the Python FSRS library with population parameters, no short learning/relearning steps and no fuzzing. Use the standard Again / Hard / Good / Easy labels and corresponding FSRS ratings. Pin the selected library version and test integration; do not maintain a handwritten numerical port or require compatibility with prototype arithmetic fixtures.

At most one explicit grade per phrase per configured learning day calls FSRS and changes its schedule. Automatic Daily/Extra selection waits for the due date, but a learner-initiated phrase-specific Practice grade can reschedule before due. Any computed return earlier than the next learning day is offered on that next day. FSRS determines later intervals from its saved phrase state and actual review time. The four buttons, return paces and daily eligibility rule are pragmatic defaults, not a claim of optimal language learning.

Settings let the learner choose how often phrases come back: **Often**, **Balanced** or **Rarely**, FSRS desired retention 0.97, 0.95 and 0.90. Balanced is the default. FSRS population parameters are fitted to general flashcard reviews, while saying a whole phrase from a situation is likely harder, so the default sits above FSRS's own 0.90 and near the higher recall threshold that [per-item scheduling research](research/spacing-and-grading.md#spacing) found effective. Settings show no percentage: the recall target is the model's prediction from other people's reviews, not a measured fact about this learner, and a bare percentage does not say how often phrases return. Each choice instead states how many times a phrase answered Good every time returns in its first month and first year, and Often and Rarely add that fewer or more phrases slip. A change applies from each phrase's next grade; saved due dates stay.

After a graded puzzle is revealed, each rating button shows above its label when that grade would bring the phrase back, as Anki does: whole learning days below a month, then months and years with one decimal (1d, 19d, 2.5m, 1.4y). There are no same-day steps, so the shortest return is 1d. The forecast uses the same scheduling as the grade. When a grade would not change the schedule because the phrase was already graded that learning day, the buttons show no return.

Keep FSRS JSON, due and initial completion instants (`studied_at` marks the first rating) and a nullable `last_review` UTC instant on each phrase. On every explicit grade, compare `last_review` with today in the currently configured timezone. If it is null or another local date, call FSRS and update its JSON, due and `last_review` together, even for an early phrase-specific Practice grade. Another grade today records completed practice without calling FSRS. Due date controls automatic selection, not grading. A new phrase’s first rating also sets `studied_at` atomically; Skip never calls FSRS or marks a new phrase rated. Looking up a phrase, Reveal, More explanation, playback and recording do not grade or reschedule it.

## Daily allowance

Each learning language has its own allowance: the limits apply separately to each language's completions, and Extra targets are kept per language. Use the learner's timezone, initially Europe/Belgrade. Store `daily_due_limit` and `daily_new_limit` settings, defaulting to 20 due and five new, as independent categories permitting up to 25 completions. Validate nonnegative integers and reject both zero. Daily reads their current values on entry and each next selection rather than snapshotting them into the session. An increase can make more eligible phrases available after the previous limit was reached; there is no stored complete flag.

Count today's Daily and Extra completions from indexed `practice_log` rows: a first rated attempt consumes a new slot, and a rated later recall consumes a due slot. Phrase-specific Practice consumes neither allowance. Opening, passing or abandoning a phrase consumes none.

Keep two date-keyed Extra allowance targets for each learning language. For each category with live configured limit `L` and today's completed count `C`, an explicit Extra action proposes `L` when `C < L`, otherwise `C + L`; store the maximum of that proposal and the existing target. Selection uses the larger of the live configured limit and stored target. A lower positive setting never shrinks a stored target. A zero category is disabled even with a prior target and receives no extension. A new learning date has no Extra target. Distinct presses without further completions do not compound the allowance; operation retries follow the [view and retry contract](#current-views-and-retries). These workload defaults are not research thresholds.

Automatic selection fills today's remaining due allowance with the phrases that have been due longest, so FSRS reviews the most overdue phrases first and a backlog never lets recently due phrases overtake them. New phrases have no schedule yet, so the new allowance is drawn at random from all new phrases rather than in import or lesson order; choosing a lesson limits the draw to that lesson. Each next item is drawn at random from those remaining due and new candidates, choosing between the two categories in proportion to their remaining slots, so due and new phrases are interleaved in random order. The learner cannot anticipate the next phrase from the previous one, as with a fixed deck order. It does not cycle through not-due phrases. Skip leaves the phrase new or due and excludes it for the current traversal. A fresh pass can offer it again.

## Completed practice

Use one `practice_log` row per rating. Snapshot the item, sentence wording, lesson,
learning language, time and learning date, mode, kind, rating and whether FSRS updated.
Keep a stable completion ID. Study, reconstruction, Skip, reveal and recording create
no rating row. Indexed log counts drive allowances and activity. Preserve completed
facts on deletion without a separate attempt history or mastery score.

Saved takes retain their own sentence, puzzle and hint snapshots and stable take IDs without an attempt foreign key; a recording is useful even when no completion occurred.

## Current views and retries

Each learning language has one mutable current-session row, so its Daily resumes independently of the others. It keeps a traversal ID, learning date, entry origin (Daily or Extra), lesson filter, active item, sentence, stage, mask and clue, the phrases still waiting for their recall and a bounded set of skipped phrase IDs. Every phrase appearance has a fresh view token distinct from the traversal ID, including ordinary advance, a repeated appearance of the same phrase and entry into Practice. Reveal, Continue and completion mutations bind to both that token and phrase identity. A stale token conflicts even when submitted with a new operation or completion ID.

**Daily** resumes the current regular view, including one opened by Extra; after a traversal ends, Start can draw the eligible ungraded phrases in a fresh pass. A new date closes an unfinished old view ungraded. A page that returns to view with a card from an earlier learning day keeps any finishing take and closes the card, so nothing can be pressed on a card the service no longer accepts. Daily and Extra then show the entry with the current day's counts; Library Practice returns to the phrase's details. **Extra** extends the date allowance and starts a fresh traversal, clearing skipped IDs; phrase selection follows separately and creates no completion. Opening phrase-specific **Practice** atomically closes any unfinished regular view of the phrase's language ungraded and invalidates its token, even for the same phrase. It clears the prior traversal's navigation and preserves the date allowance. Opening the same phrase again on that day resumes its unfinished Practice card. Practice is the sole valid view until it returns to details; subsequent Daily selects a fresh view instead of restoring the old one. Changing lesson affects the next new view, not the current phrase.

Each deliberate Extra press has a new stable operation ID; transport retries reuse it. One SQLite transaction persists its request payload, allowance changes, traversal replacement and result. An exact retry returns the persisted result without recalculating targets or replacing the current traversal, even after later completions, another tab's actions, a date change or restart. Changed payload under that ID conflicts. The client treats a replayed result as acknowledgement of that operation and reconciles the current view rather than restoring a superseded view.

A rating and Skip both advance the view after validating the phrase and view token in a single SQLite transaction. A rating logs the attempt and updates FSRS when eligible. Skip stores only traversal navigation and retry state, which expires when a fresh traversal begins. Resolve a persisted completion ID before checking current-view validity: an exact retry returns its original result even after later advances or restart; changed payload under that ID conflicts. A previously uncompleted stale view conflicts. Replayed responses cannot restore superseded client state. Failed saves leave the same card with an actionable retry using the same ID and no partial work. Rating and Skip advance immediately.

Apply the same retry and stale-view rules to **Continue** so it cannot skip a stage.
Persist the selected sentence, mask and clue through reload, history and exact retries.
Each new stage gets a fresh view token so a late take stays with the stage it came from.

## Deletion

**Delete** in phrase details or on either side of the displayed practice card requires confirmation. The confirmation names a visible phrase and uses generic wording while the answer is hidden. It states that the phrase, all its sentence references and recordings will be permanently removed. Cancel leaves the screen and current view unchanged. Confirmed deletion invalidates its active view, removes phrase and takes, and blocks late uploads from recreating it. Deleting the current Daily or Extra card advances without a grade or practice-log row. Deleting an earlier card removes its appearances from session navigation and returns to the same current card. In phrase-specific Practice it returns to the Library. Completed log rows keep their wording/lesson snapshots and a nullable phrase reference so past practice remains truthful. [Durable file cleanup](architecture.md#deletion-cleanup) handles interruption and unlink failure separately from the database transaction. A replacement phrase is a fresh import. There is no Suspend/Restore state. Never label a phrase fluent, automatic or mastered from a schedule or recording.

## Evidence behind the loop

- [Spaced practice and retrieval](research/spacing-and-grading.md) support returning on later days and retrieving after initial success. They do not select FSRS or an exact interval.
- [Study, feedback and help](research/phrase-prompts.md#study-first-when-the-phrase-is-unfamiliar) support studying unfamiliar wording and correcting failed attempts; they do not prescribe a separate first-meeting interface. They do not require a multi-step hint ladder or timed repair queue.
- [Spoken production](research/phrase-prompts.md#match-practice-to-use) motivates saying the response. A silent self-check is permitted for convenience but is not evidence of spoken fluency.
- [Variable cues](research/phrase-prompts.md#vary-the-prompt) motivate rotation; the evidence does not establish spontaneous conversational transfer.
