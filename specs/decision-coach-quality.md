# Coach content quality release decision

**Comparison complete. Keep the current Coach version. The validator no longer treats
bold grammatical/support words as competing expressions.**

The user accepts the freshwater detail as nonblocking. No further factual-review stage or
prompt work is required for this task, and this comparison creates no content-based
release hold. Rollback is not recommended. The narrow validator fix has completed content
acceptance; every implementation delivery separately requires the full software gate and CI.

The completed English/German measurements below retain their original review rubric,
error counts and scores. They establish the false rejection, but do not establish
meaningful quality degradation caused by the current rules or the narrow patch. Small
subjective score differences do not establish a causal regression. Accepting this fix
does not make every sampled output correct or establish learning effectiveness.

Exact-form cues, correction handling, language separation and Russian help for German
remain in place. The [limits of the learning evidence](research/README.md#what-this-does-not-establish) apply independently of card quality.

## Puzzle cards

**Use the current puzzle and hint rules, with a reader who tries every front blind before the
review, on both subscription routes.** On the same inputs a fresh blind reader found none of their
28 cards unusable or wrong, against six of 28 from the preceding instructions, and rated their cues
clearly higher. That is worth the extra tokens and waiting measured below.

**Independent blind reading of the preceding instructions** (`31ac61e1b`). A fresh reader judged 38
cards, thirty for typed inputs and eight from a course lesson made with an earlier version of the
guide: 25 clean, 12 weak, one unusable and none wrong. The unusable card asked for **der Bank** with
a hint that names a feminine article, which a beginner reads as **die**. The weak cards had an
easier puzzle that dropped only **It's** or **That**, or left only an -ing ending; a clue that gave
half of a two-letter gap; a dative article inside a card about the noun; a sense fixed in one puzzle
only; or a clue that repeated the front. The current rules answer each of these.

**Paired measurement, 2026-12-26.** Sixteen fresh inputs, eight English B2+ and eight German A1, ran
once per version and route: `claude-opus-5-5` and `gpt-6.1-sol`, both medium. They are weighted to
nouns with articles, supplied sentences in the dative and accusative, separable verbs, -ing forms
and fixed routines, with one unusable input per language.

| Version | Route | Cards | Correct rejections | Failures | Calls | Tokens | Tokens per card | Mean time per card |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Preceding | Claude | 14 | 2 | 0 | 39 | 503,947 | 34,382 | 37 s |
| Current | Claude | 14 | 2 | 0 | 89 | 928,991 | 64,714 | 55 s |
| Preceding | Codex | 14 | 2 | 0 | 42 | 657,893 | 44,888 | 51 s |
| Current | Codex | 14 | 2 | 0 | 89 | 1,237,935 | 86,297 | 70 s |

The current version costs nearly twice the tokens and 18–19 seconds more per card. The reading calls
are small, about 6,500 tokens each on Claude and 11,600 on Codex, nearly all of it CLI overhead, and
make up about 60% of the increase on Claude and 80% on Codex. More frequent revisions and second
reviews make up the rest. The Claude usage limit interrupted the run after three cards; the inputs
it cut off ran after the reset and count once.

**What the blind reader contributes.** Its first answer was the expected one on every one of the 204
fronts it read, Serbian included, so it does not detect a front that misleads a beginner but not a
fluent speaker. The easier fronts of a card are also read in one call, where 38 of the 109 stood
beside another front that shows their hidden words, so for those the expected answer proves less.
Its use is the second answer: it offered one on 37 fronts. That changed the hint of eight of sixteen
Codex cards, for example **zuziehen** beside **zumachen** and **green** beside **gullible**, and the
situation of one of sixteen Claude cards. Some of these changes only add a word count to rule out a
near variant such as **keep on interrupting**, which makes the hint longer without helping the
learner much.

**Independent blind reading of the paired cards.** A fresh reader judged all 70 cards of the
measurement together, without knowing which version or route made each.

| Cards | Clean | Weak | Unusable | Wrong | Mean cue quality |
|---|---:|---:|---:|---:|---:|
| Preceding instructions, 28 | 18 | 4 | 5 | 1 | 3.46 |
| Current instructions, 28 | 24 | 4 | 0 | 0 | 4.18 |
| Course lesson, 10 | 8 | 2 | 0 | 0 | 3.10 |
| Serbian, 4 | 3 | 1 | 0 | 0 | 4.00 |

The weak cards of the current instructions had two levels one letter apart, a picture that led to
**fit** instead of **suit**, a hint in German for Russian support, and a hint that invented an
unrelated scene. The weak lesson cards repeated the answer's own small words in the meaning. The
lesson's cues score lowest because several are contrived or repeated.

**The final wording of the rules against these defects was checked on development inputs only:** four
per route, not held out, and read by the implementer alone. The paired figures above describe the
wording before it.

**The implementer inspected every output.** On both routes the current cards name the case for **auf
dem Teppich** and **den Koffer**, hide the noun alone after **meiner**, and give each verb of **mind
waiting** and **keep interrupting** a puzzle; the preceding cards of both routes ask for **dem**
with a plain masculine label and hide only the -ing ending. Weak spots seen in the current cards:
the Claude **abholen** card uses the same hint in both puzzles of its first sentence, and particles
are sometimes cued by nothing better than their opposite.

**Course lessons.** `gpt-6.3-astra`, high, prepared one lesson of fourteen phrases from the import
guide alone; one example hint in the guide was corrected afterwards, from its feedback. It published
on the first submission in five minutes and 22 seconds: ten phrase cards, twenty sentences and forty
puzzles, the fourteen course recordings unchanged under their own sentences, and six authored
sentences with generated speech. It used 1,378,013 tokens, including 251,500 in the three sessions
it started to read the fronts blind and to review; 95% of the input was cached. A smaller lesson of
eight phrases took three and a half minutes and about 600,000 tokens without its reviewer, with an
earlier version of the guide.

**Still provisional:**

- The final wording of the rules has no held-out measurement and no independent reading.
- Quality is not compared with earlier samples, whose inputs and readers differ.
- Generated speech has not been listened to.
- The Gemini free route was not measured again, because its instructions and card rules did not
  change.
- Serbian has only the four cards described below on the current instructions.
- A card changed by the second revision or the repair gets no further language review. This is an
  [accepted limit](decision-external-preparation-agent.md#preparation-by-provider).

The [used-up inputs](coach-measurement.md#held-out-inputs) cannot serve as held-out evidence again.

## Serbian content assessment

**The current puzzle instructions are accepted for Serbian on a small sample:** two inputs per route,
`claude-opus-5-5` and `gpt-6.1-sol`, both medium, produced four cards without a failure. The same
blind reader found three clean and one weak, with a mean cue quality of 4.0; their confidence in
Serbian was high for the clean cards and medium for the weak one.

The 2026-12-16 assessment used unchanged code at `81ec3490f8349658b72f7c1d5d4f524b5fee7cb7` and ten
held-out inputs spanning words, expressions, reflexive inflection, unique spelling
corrections and rejection controls in Latin and Cyrillic. Serbian meaning layers and
optional Russian detailed help followed the learner's translation-off choice under the
[measurement rules](coach-measurement.md).

Codex subscription (`gpt-6.1-sol`, medium) completed all ten inputs: eight enriched
cards and two appropriate rejections. Claude subscription (`claude-opus-5-5`, medium)
hit its five-hour usage limit on the first input; the other nine were unrun. Gemini free
(`gemini-4-hydrogen-low`, low) delivered five basic cards, then hit weekly quota on the
sixth input; the remaining four were unrun. Neither quota failure was retried, and no
model was switched. These limits leave partial-route coverage explicit; full route
qualification is outside this assessment's acceptance.

The implementer inspected every outcome. Fresh independent blind review of all 17
outcomes found zero material errors in the 13 final cards, two appropriate rejections,
two quota failures and no unresolved semantic blocker or major. Modest cues and disputed
intermediate review judgments did not establish a production defect. Basic source gaps
retain the [permitted inflected wording](decision-targeted-drilling.md#basic-wording-practice):
`se snađe` correctly fills the supplied sentence for `snaći se`. No runtime or prompt
change is warranted by this sample.

The eight measured Codex cards were published with real Piper references into isolated
app data and exercised through the matching built Vue client and real Python server.
Muted practice, synthetic recording and controlled scheduled recall passed in Chromium
and WebKit. The muted checks provide no evidence about [audible playback or pronunciation](decision-recording-and-comparison.md#acceptance-boundary).

## English/German scope and method

The pre-fix current behavior was measured at `91534ec388366e6bfa99e4c35d53c9720cba3e98`
(`v0.5.0`); Coach source is unchanged at `dffdf8566a2293aa7bff991f14d810525b40cae3`.
The historical paid baseline is `f382e58d3348915e36def7ead2bedaeb69aafb69`, after
English/German separation and German preparation with Russian help, before the stricter
correction and exact-form rules. Free baselines are the completed November 25/26 runs;
the German baseline includes the whole-gap fallback fix at `a14c0b31d`.
This historical baseline is not the immediately preceding release `v0.4.0`.
In the evidence tables, “current” denotes this pre-fix arm and “candidate” denotes the
accepted validator patch, so the measurements retain their original arm identities.

Each route used the fixed 12 English and 10 German inputs under the
[measurement rules](coach-measurement.md).
The original comparison contains 66 outcomes per version and all 132 blind judgments.
The current sample comprises 44 new paid requests and 22 same-day free results, all inspected.
The fix trial contains 44 outcomes per version and all 88 fresh blind judgments, plus
independent review of 16 diagnostic outputs and the recovered draft. Every final outcome
was also inspected directly. Anonymous IDs hid version identity; each comparison rescored
both versions together. Scores below are paired within a review batch, not calibrated
across different batches. Missing cards are counted separately from quality-score means.

| Route | Model | Effort |
|---|---|---|
| Claude subscription, both comparisons | `claude-opus-5-5` | medium |
| Codex subscription, both comparisons | `gpt-6.1-sol` | medium |
| Current Gemini free | `gemini-4-hydrogen-low` | low, encoded in model ID |
| Historical Gemini free | `gemini-3.8-flash-low` (retired) | low, encoded in model ID |
| Fresh independent semantic reviewers | `gpt-6.1-sol` | medium |

Paid calls used normal subscription access; free calls used Antigravity. No billable API
or provider substitution was used. Claude envelopes confirm the model; Codex attribution
comes from its explicit launch command because usage events do not report a model.

## Current version versus historical baseline

**Result: retain the current version with the false rejection fixed.** The comparison
finds a blocked valid card, a sampled definition problem and small score differences,
alongside the improvements below. It does not establish a causal quality regression.

| Measure | Historical baseline | Current version |
|---|---:|---:|
| Prepared cards from 66 inputs | 57 | 56 |
| Correct rejections | 9 | 9 |
| Final preparation failures | 0 | 1 |
| Cards with a material language error | 0 | 1 |
| Ambiguous free partial-form instructions | 7 | 0 |

| Language / route | Matched cards | Cue quality, before → current / 5 | Help quality, before → current / 5 |
|---|---:|---:|---:|
| en / claude | 10 | 4.500 → 4.300 | 4.600 → 4.700 |
| en / codex | 10 | 4.000 → 4.000 | 3.200 → 3.200 |
| en / gemini-free | 10 | 2.700 → 3.200 | — → — |
| de / claude | 8 | 3.875 → 3.875 | 4.250 → 4.250 |
| de / codex | 9 | 3.556 → 3.556 | 4.000 → 4.000 |
| de / gemini-free | 9 | 3.556 → 3.556 | — → — |

The concrete findings are:

- **False semantic rejection:** German Claude failed to deliver a card for
  `sich Sorgen machen — Mach dir keine Sorgen, das klappt schon.` The final draft teaches
  `Mach dir keine Sorgen`; its hint `keine Sor... / um mich` is rejected because grammatical
  `**um**` in the help is inferred to be a competing expression. The identical draft fails
  both current and `f382e58d3` validators. Unbolding only `um` removes every current
  mechanical finding; independent review confirms the draft is linguistically valid.
  Bold-format conformance and lexical competition are separate judgments.
- **Wrong definition:** the current Claude `der See` card defines a lake as
  “большой водоём с пресной водой”. Fresh water is not a defining requirement.
  [Duden defines the word without a salinity restriction](https://www.duden.de/rechtschreibung/See_Binnengewaesser).
  The user accepts this detail as nonblocking; no freshwater-specific runtime check exists
  or is added.
- **Small cue-score decline:** English Claude falls from 4.50 to 4.30. This is a
  small subjective sample difference, not proof of a systematic regression rate.

All 78 current authored gaps accept their actual studied forms. Inflected targets such as
`came up with` and `Mach dir keine Sorgen` remain possible; exact-form consistency does
not require choosing an infinitive or lemma. All 12 typo/capitalization outcomes across
the three routes are valid. Current cards avoid the original misspelling, and seven
English free instructions now clearly request the whole wording.

Free German limitations are unchanged: all nine cards use partial wording; only one of
four noun cards includes its article (`das Auto`). Separable and reflexive source wording
can fall back to a partial form. Paid noun cards retain articles. Within-card inflection
variety and long-term learning impact were not measured.

## Why rollback is not the remedy

`v0.4.0` and `v0.5.0` have identical card prompts, preparation flow, card/hint validators
and basic-card builder. Rolling back one release retains the behavior at issue and loses
the replacement for the retired free model. A broader rollback to the pre-rule baseline
also retains the reproduced checker defect and loses the measured instruction/correction
improvements. The sampled definition error is real, but the comparison does not establish
that reverting the exact-form rule prevents it. Retain the current version with the narrow
validator fix; rollback has not been verified to restore quality.

## Accepted validator fix

**Result: the narrow measured patch removes the false rejection.** Bold help terms no
longer imply a competing expression. The patch leaves prompts, schemas,
provider models and the free route unchanged, relying on the existing model reviewer for
semantic contrast checks. Its saved patch SHA-256 is
`faeb6dd872a6be2c014da830b65db8104d4d72cf53328226d5d99df35f7f9625`.
Mechanical hint, gap and correction checks remain; the existing reviewer/revision flow
continues to judge genuine competing expressions. No word whitelist, special case,
additional final review round or provider call is required by this fix.

Replaying the same 44 saved final drafts changes acceptance from 37 to 38, with only the
false rejection changing. This isolates the validator effect from fresh generation.
The separate full-generation comparison produced the following outcomes:

| Measure | Current paid code | Candidate |
|---|---:|---:|
| Final cards from 44 inputs | 37 | 38 |
| Correct rejections | 6 | 6 |
| Final preparation failures | 1 | 0 |
| Cards with material language errors, same fresh review | 1 | 2 |

The candidate recovers the blocked German card. All 44 final outcomes pass automated
outcome/correction/card checks, and all 79 authored gaps fit their studied form. Independent
probe review confirms that both routes caught all eight deliberately bad contrast hints
and made no false contrast allegation on the eight grammatical/support controls.
Unrelated incorrect suggestions in those reviews were retained; these probe results do
not establish that every review claim was correct.

The fresh candidate sample retains the freshwater-only lake definition and includes two
additional wrong claims:

- Its `See` help assigns plural `die Seen` to feminine `die See` meaning sea.
  [Duden marks that sense as without a plural](https://www.duden.de/rechtschreibung/See_Meer);
  the feminine plural belongs to the separate wave sense.
- Its `reluctant` help says `reticent` concerns only speaking.
  [Merriam-Webster records the established broader reluctant sense](https://www.merriam-webster.com/dictionary/reticent).

These errors occur on two Claude cards. Codex has no material language error in either arm.
Four reviewer spelling-policy flags were adjudicated as too broad: valid `morgen` versus
`der Morgen` meaning distinctions are permitted, and the `their` cards explain grammatical
or semantic differences between valid words without discussing the original typo or wrong
letters. Those flags are retained in raw reviews but are not counted as policy violations.

| Language / route | Matched cards | Cue quality, current → candidate / 5 | Help quality, current → candidate / 5 |
|---|---:|---:|---:|
| en / claude | 10 | 4.500 → 4.200 | 4.000 → 3.900 |
| de / claude | 8 | 4.000 → 4.125 | 3.875 → 3.750 |
| en / codex | 10 | 4.700 → 4.600 | 4.000 → 4.000 |
| de / codex | 9 | 4.444 → 4.222 | 4.000 → 3.889 |

The candidate passes recovery, final card-yield and diagnostic contrast checks. The
fresh sample contains more error cards and several lower cue/help means; these facts are
retained, but unchanged prompts and stochastic generation do not establish that removing
the bold-span inference caused those errors or score shifts. The user's practical
acceptance standard therefore supports this narrow fix without a new factual-review
workflow. It does not certify the additional language claims above as correct.

Completed results were not regenerated to select a favorable outcome. Two Codex quota
interruptions were preserved; after reset, German case 7 resumed from its saved preparation
rather than regenerating it.

## Usage and software evidence

Tokens include uncached input, cache read/write and output including thinking. Times are
sums of request durations, not wall time. The two failed Codex review calls report no usage,
so candidate Codex token totals and means are lower bounds. Independent collaborator usage
is unavailable and excluded. Setup/model differences prevent causal token-efficiency claims.

| Sample / route | Requests | Calls | Known tokens | Mean tokens/call | Calls/request | Summed seconds |
|---|---:|---:|---:|---:|---:|---:|
| Historical / claude | 22 | 81 | 1,889,963 | 23,332.9 | 3.682 | 1543.7 |
| Historical / codex | 22 | 51 | 3,170,303 | 62,162.8 | 2.318 | 1049.0 |
| Historical / gemini-free | 22 | 22 | 280,903 | 12,768.3 | 1.000 | 532.4 |
| Current / claude | 22 | 80 | 1,336,268 | 16,703.3 | 3.636 | 1164.8 |
| Current / codex | 22 | 51 | 966,966 | 18,960.1 | 2.318 | 769.1 |
| Current / gemini-free | 22 | 22 | 292,907 | 13,314.0 | 1.000 | 215.6 |
| Candidate / claude | 22 | 74 | 1,232,576 | 16,656.4 | 3.364 | 1081.4 |
| Candidate / codex | 22 | 55 | 1,007,310 | 18,314.7 | 2.500 | 999.7 |
| Diagnostic reviews / claude | 8 | 8 | 137,947 | 17,243.4 | 1.000 | 176.3 |
| Diagnostic reviews / codex | 8 | 8 | 154,363 | 19,295.4 | 1.000 | 229.2 |

Candidate generation plus probes used 145 attempted calls and at least 2,532,196 known
tokens. The candidate had 22 Claude attempts and 24 Codex attempts for 22 inputs per route.

The isolated measured candidate passed 158 focused tests, focused Ruff/Pyrefly checks and
independent code review. Those checks are separate from the semantic measurements. The
full ordered local and CI [implementation gate](../AGENTS.md#done-gate) applies to every implementation delivery;
the measurement did not run that gate and its focused checks do not replace it.
Software checks do not establish language correctness, learning transfer, speech quality
or attended device acceptance.

## Evidence retention

This tracked spec is the authoritative current release decision and preserves the decisive
results, provenance, defects, scores and usage without requiring private local files.
Raw outputs, blind keys/reviews, harnesses and intermediate attempts remain intact in the
ignored developer workspace under the privacy boundary; do not treat them as disposable:

- `.phrase-gym-coach/coach-cards-20261226b/`: paired puzzle-card runs, Serbian cards, second lesson
  trial, and one blind set that mixes both versions and the lesson.
- `.phrase-gym-coach/coach-cards-20261226/`: puzzle-card runs of the preceding instructions, first
  lesson trial, and the independent reading of 38 cards.
- `.phrase-gym-coach/cloze-puzzles-20261225/`: twelve independently read puzzle cards.
- `.phrase-gym-coach/quality-regression-20261206/`: original comparison and 132 judgments.
- `.phrase-gym-coach/hint-contrast-trial-20261207/`: isolated patch, probes and replay.
- `.phrase-gym-coach/quality-verification-20261210/`: final decision, complete comparisons,
  88 paired judgments, conformance audit and artifact checksums. Its recorded rejection
  verdict predates the user's accepted practical standard; the current decision is above.
- `.phrase-gym-coach/quality-verification-20261210-resume1337/`: preserved continuation.

Do not accumulate later run logs in this spec. Update the current decision when accepted
behavior changes it; Git retains superseded decisions and their evidence.
