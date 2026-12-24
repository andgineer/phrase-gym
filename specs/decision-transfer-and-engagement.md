# Phrase practice and adult engagement

The learner builds memories for useful language and practises [speech mirroring](decision-recording-and-comparison.md).
The session ends with recall and mirroring. The learner uses the language later in real conversations.

## Daily and Extra phrase recall

Daily, Extra and phrase-specific Practice use the [same learning progression](decision-core-trainer.md#new-phrases).
The game is solving [varied clozes](decision-targeted-drilling.md#puzzles-and-hints).
A change of sentence or puzzle never creates another due item or new allowance slot.
The [trainer](decision-core-trainer.md#daily-allowance) owns selection and allowances.

## Evidence and history

Count [rated attempts](decision-core-trainer.md#completed-practice) separately from
saved recordings. The learner may mirror the same sentence many times without a
rating. Only the original recall attempt is eligible for grading.

Do not label expressions automatic, fluent or mastered from card intervals, phrase counts, weekly targets or recordings. Software checks verify these distinctions and saved state; they do not establish learning effectiveness. No mandatory learner experiment is a delivery gate.

## Practice entry and today's facts

Below the [language line](decision-personal-preferences.md#separate-learning-languages), entry shows a Start card and the practice facts. The lesson selector is a compact chip at the top right: **All lessons** or the chosen lesson; opening lists choices, typing narrows them, and leaving keeps the selection. Large **due** and **new** numbers show what **Start** will offer under Daily's remaining allowances, including Extra targets and the navigation state of any resumable traversal. The server owns this calculation and includes a resumable regular card even after a lesson or limit change. **Start** opens or resumes Daily. While cards wait it is the sole action. Once nothing waits, finished wording and the next due date replace the numbers, Start stays disabled, and **Extra** appears only when a fresh traversal would offer eligible phrases, including those beyond the remaining allowance. An empty library says **Add your first phrase with Coach to begin.**, linking to the Coach page.

The Practice, Library, Coach and Settings tabs share one bar. Leaving a card through any tab retains its complete recording and the regular server view for Start to resume. There is no Stop button. A card's progress line is **3 / 20 due** or **… new**, prefixed **Extra ·** for Extra; phrase-specific cards say **Practice**. Library places a full-width phrase search first, then the lesson chip, or **Searching all lessons.** during search. Results show wording, Used for and lesson. Search offers to open Coach with the trimmed text after no match or through a quiet link after matching results. Neither practice mode starts automatically.

An exhausted Daily or Extra traversal returns to entry with a completion message and a practice-facts panel below the entry panel. All facts span every lesson and read from completed practice and current phrases. **Today**, **Total** and **In long-term memory** describe the selected language, because they mirror its allowance and library; **Progress** and the streak count every language; nothing stores a daily total or a complete marker, so a live limit increase, Extra or a new eligible phrase lets the same Daily entry continue. An entry left open re-reads its counts, lesson choices and any open studied list on return to view only when its [stored reads](decision-online-only.md#stored-reads-and-sync) are no longer current. A same-day refresh keeps the loaded range, while a new learning day starts its own list. A completion message is shown only on the learning date it appeared.

- The panel is laid out for a phone screen. Each group's title carries its leading numbers: "—" separates the label from them and "/" separates the numbers, while "·" separates the parts listed below. A part that is zero is left out.
- **Today — 20 recalls / 5 new** counts today's rated later recalls and new attempts across Daily, Extra and Practice. Below it come the ratings, and the recordings made today that are still saved. Takes still waiting to upload from this browser are counted apart from Today, whatever day they were captured; a refused take keeps its own discard error instead. **See today’s phrases** pages through today’s completions for phrases still in Library, in order. Each row keeps the wording, kind, rating, mode and lesson recorded at completion. The list refreshes after phrase or lesson deletion. Practice totals, streaks and the weekly target still include completed work for deleted phrases.
- **Progress — 3 days** gives the days with practice, then everything done in them: recalls, rated new phrases, the ratings, and recordings still saved. It counts every rating, including those for phrases later deleted. A raw completion total is not shown because the separate figures describe the activity.
- **Total — 111 phrases** describes the current library: how many are due now, rated and due later, and still awaiting a first rating. These match the **All lessons** counts, and due phrases beyond today's Daily allowance still count as due now. No date is named, because after a completed Daily a date would read as more work owed today, while Daily offers further due phrases only on a later learning day.
- **In long-term memory** counts phrases whose FSRS stability, the days until predicted recall falls to 90%, has reached 21 days, the interval at which Anki calls a card mature. This is a model estimate. Hide it while zero. A phrase rated **Again** loses stability and can leave the count until it is rebuilt.
- The streak follows [adult engagement](#adult-engagement).

Apart from the long-term memory count, no mastery score, per-phrase mastery label, scheduling-history timeline or longest-gap highlight is shown.

Phrase details show each sentence with its own reference and takes, **Used for** contexts, short meaning, lesson, any external source attribution, the shared due date, **More explanation** and **Practice**. Looking a phrase up never changes its schedule. **Practice** opens it on the shared card and returns to its details. The details menu offers **Move to another lesson…** among existing lessons in that language and **Delete phrase…**. A move preserves phrase identity, its schedule, audio, recordings and earlier lesson snapshots. Phrase search, lesson choices and saved recordings are paged with **More** and say when nothing matches.

In Library, **Delete lesson** removes an empty selected lesson immediately. When it contains phrases, ask for confirmation with its title, the phrase count and the number of phrases per language for a shared lesson. Check membership again before deletion and ask for confirmation again if the confirmed contents changed and phrases remain. Practice and Library fall back to **All lessons** when the selected lesson is deleted. [Deletion and file cleanup](architecture.md#deletion-cleanup)

## Adult engagement

Adults are the intended audience. [Motivation research](research/motivation.md) supports designing for choice, a sense of progress and meaningful activity, while separating enjoyment from persistence and learning.

Entry shows a visible **current practice streak** and a personal best, derived from the distinct learning dates of completed practice. A learning day counts when the learner completes a rating in Daily, Extra or phrase-detail Practice, regardless of rating or recording; opening, revealing, abandoning or leaving through a tab alone does not count. Each completion keeps the learning date of the timezone in force when it was completed, so a later timezone change affects only which day is today. Before today has practice, the current streak may still show the run ending yesterday; it resets after today ends without practice. Missing a day resets the current consecutive-day count but never erases the best streak or accumulated work. The streak has no effect on FSRS and is never used to shame the learner.

Choice, a clear finish and a sense of progress come from what practice already offers: Daily or Extra on a chosen lesson is a short bounded session with varied cues and a completion message, and the practice facts are an informative record of accumulated work. Progress stays factual, each figure with its own label, with no single invented fluency score.

### Weekly target

A strict daily streak is the one engagement element the evidence flags as risky: a broken streak leads people to drop off, less so when the break is repairable, and a single missed day does not harm habit formation. The weekly target is the forgiving counterpart to the streak.

- The learner chooses a modest number of practice days per week, from one to six: with seven, a single missed day would lose the week. Entry shows this week's practice days against it beside the streak. A practice day is counted exactly as for the streak; a week runs Monday to Sunday in the configured timezone.
- The learner can change the target at any time and pause it; a pause keeps the chosen number for resuming. No target is set until the learner chooses one, and practice is fully usable without it. Entry shows no weekly line while no target is in force.
- A missed day leaves the week reachable. A missed or paused week leaves no debt: no shortfall is carried forward, no missed-week count is shown, and accumulated progress and the best streak are untouched. Returning after a break offers the ordinary Daily allowance.
- The target has no effect on FSRS, allowances or card selection, and is never used to shame the learner.

The target is a default to refine from actual use, not a scientifically optimal prescription.

### Not planned

There are no missions, points, achievements or other rewards. Expected rewards for completing a task can reduce intrinsic motivation while informative progress feedback does not; points raised enjoyment without reducing dropout; and gamification effects faded within weeks. A mission would only rename the existing lesson choice. There is likewise no public leaderboard, competition, child-oriented presentation, virtual economy or streak-based penalty.
