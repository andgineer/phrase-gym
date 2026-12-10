# Coach content quality release decision

**Release status: hold the unchanged card-generation behavior. Rollback is not recommended.
The experimental validator fix is rejected and must not be applied.**

The quality assessment completed on 2026-12-10. No comparison cases or semantic reviews
remain pending. This is a completed negative result, not an unfinished verification task.
The [remaining Coach work](plan/coach-implementation.md#resolve-content-quality-blockers)
is to fix the demonstrated defects and qualify that changed behavior.

## Scope and method

The current behavior was measured at `91534ec388366e6bfa99e4c35d53c9720cba3e98`
(`v0.5.0`); Coach source is unchanged at `dffdf8566a2293aa7bff991f14d810525b40cae3`.
The historical paid baseline is `f382e58d3348915e36def7ead2bedaeb69aafb69`, after
English/German separation and German preparation with Russian help, before the stricter
correction and exact-form rules. Free baselines are the completed November 25/26 runs;
the German baseline includes the whole-gap fallback fix at `a14c0b31d`.
This historical baseline is not the immediately preceding release `v0.4.0`.

Each route used the fixed 12 English and 10 German inputs under the
[measurement rules](plan/coach-implementation.md#measurement-and-qualification).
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

**Result: fails the no-degradation release criterion.** The lost valid card and material
definition error prevent a quality pass, despite improvements in other measures.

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

The concrete failures are:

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
that reverting the exact-form rule prevents it. Keep the current code while resolving the
specific release blockers; do not claim rollback has been verified to restore quality.

## Experimental validator fix

**Result: rejected on overall quality; remains unapplied.** The candidate removes the
inference that every bold help term is a competing expression. It leaves prompts, schemas,
provider models and the free route unchanged, relying on the existing model reviewer for
semantic contrast checks. Its saved patch SHA-256 is
`faeb6dd872a6be2c014da830b65db8104d4d72cf53328226d5d99df35f7f9625`.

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

The candidate retains the freshwater-only lake definition and adds two wrong claims:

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

The candidate passes recovery, final card-yield and diagnostic contrast conditions. It
fails the conditions for no new material defect and no lower paired cue/help scores.
Newly sampled errors do not prove the narrow validator patch caused them; they still
prevent this trial from satisfying its acceptance conditions. Completed results were not
regenerated to select a favorable outcome. Two Codex quota interruptions were preserved;
after reset, German case 7 resumed from its saved preparation rather than regenerating it.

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

The unchanged isolated candidate passed 158 focused tests, focused Ruff/Pyrefly checks and
independent code review. The full ordered pre/test gate and candidate CI were not run:
quality acceptance failed, so the candidate was not applied. Software checks do not
overrule the semantic result.

Existing commit `dffdf8566a2293aa7bff991f14d810525b40cae3` had successful
[CI](https://github.com/andgineer/phrase-gym/actions/runs/48383638840),
[static checks](https://github.com/andgineer/phrase-gym/actions/runs/48383639080) and
[documentation](https://github.com/andgineer/phrase-gym/actions/runs/48383638853) workflows,
inspected separately on 2026-12-10. No implementation, release or learner-library publication
was performed by the verification. Learning transfer, speech quality and attended device
acceptance remain separate from this completed content assessment.

## Evidence retention

This tracked spec is the authoritative current release decision and preserves the decisive
results, provenance, defects, scores and usage without requiring private local files.
Raw outputs, blind keys/reviews, harnesses and intermediate attempts remain intact in the
ignored developer workspace under the privacy boundary; do not treat them as disposable:

- `.phrase-gym-coach/quality-regression-20261206/`: original comparison and 132 judgments.
- `.phrase-gym-coach/hint-contrast-trial-20261207/`: isolated patch, probes and replay.
- `.phrase-gym-coach/quality-verification-20261210/`: final decision, complete comparisons,
  88 paired judgments, conformance audit and artifact checksums.
- `.phrase-gym-coach/quality-verification-20261210-resume1337/`: preserved continuation.

Do not accumulate later run logs in this spec. Update the current decision when a qualified
fix changes it; Git retains the superseded decision and its evidence.
