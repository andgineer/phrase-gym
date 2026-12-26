# Coach measurement and qualification

Use the [preparation rules for each provider](decision-external-preparation-agent.md#preparation-by-provider) and the [standing authorization](plan/implementation-plan.md#standing-authorization-for-the-local-english-demo). Real calls use subscription or free access only, with no API keys or paid fallback. Specify the exact model ID and supported effort for every call.

Scope live checks to the providers, platforms and voices relevant to a requested change, a reported issue or the learner's actual use. Report which combinations the evidence covers. Keep the required software checks and content reviews independent of this on-demand testing.

## Held-out inputs

Keep evaluation inputs separate from prompt editing. For English, use the 12 inputs in `.phrase-gym-coach/compare-20261125/harness.py`. For German, use the set fixed on 2026-11-26 in `.phrase-gym-coach/german-step-20261126/held-out-set.json`. Verify each additional language separately with its own held-out set.

An input is used up once it appears in an instruction, the guide, a test fixture or a development
run, or once its result has guided a change to the instructions. It then serves development only.
These are used up:

- from the fixed 12 English and 10 German inputs: **reluctant**, **on the fence**, **take it for
  granted**, **by and large**, **get the hang of**, **See** and **anrufen**;
- from the first puzzle-card run: **tedious** (typed **tedius**), **run into**, **make up**, **can't
  help laughing**, **not only … but also**, **It's on me.**, **pull some strings**, **have trouble
  sleeping**, **fair**, **good evening everybody**, **qwrt plomb**, **Geschwister**, **aussteigen**,
  **Bank**, **Regenschirm** (typed **Regenschrim**), **einladen**, **Wie viel kostet das?** and
  **von … bis**;
- from the second puzzle-card run: **mind waiting**, **keep interrupting**, **bite the bullet**,
  **Suit yourself.**, **gullible**, **put off**, **for the time being**, **frand lopsig**,
  **Teppich**, **Koffer**, **Brücke**, **Nachbarin**, **abholen**, **zumachen**, **Gute Besserung!**,
  **Krlumpf tasni**, and Serbian **gužva** and **zaboraviti**;
- from the course lesson: **would you rather … or**.

The next change to the instructions needs a fresh set, chosen before development starts, searched
for in the repository and the earlier runs, and named here afterwards.

Run one request per input per route so each result pairs with its baseline. Reuse `harness.py` and `analyze.py` from `.phrase-gym-coach/restricted-20261129`, which build each paid route as Coach does, and `gemini_harness.py` from `.phrase-gym-coach/german-step-20261126`. Write each run to its own dated folder under `.phrase-gym-coach/`.

## Blind review

Inspect every output yourself. A reviewer who did not write the code under test also judges the outputs blind in a fresh session. Keep version identities in a separate key. Rescore the baseline in the same blind batch so both versions use one scale. Follow `semantic-review.json` to record material errors with quotes, cue quality from 1 to 5, help quality and a note.

## Usage and reporting

Sum uncached input, cache reads, cache writes and output tokens. Count reasoning or thinking inside output. Read Codex usage from `--json` events, which the harness adds without changing the prompt, model or effort. Read Claude usage from its JSON envelope. Count every retry and report totals, per-call means, calls per request and elapsed time.

Report semantic review, software checks, token numbers and attended audio acceptance separately. Each implementation delivery requires the ordered [repository gate](../AGENTS.md#done-gate) and CI.
