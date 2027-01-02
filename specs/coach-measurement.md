# Coach measurement and qualification

Use the [preparation rules for each provider](decision-external-preparation-agent.md#preparation-by-provider) and the [standing authorization](plan/implementation-plan.md#standing-authorization-for-the-local-english-demo). Real calls use subscription or free access only, with no API keys or paid fallback. Specify the exact model ID and supported effort for every call.

Scope live checks to the providers, platforms and voices relevant to a requested change, a reported issue or the learner's actual use. Report which combinations the evidence covers. Keep the required software checks and content reviews independent of this on-demand testing.

## Held-out inputs

Keep evaluation inputs separate from prompt editing. The fixed [input sets](../scripts/coach_inputs.json) hold the 12 English and 10 German inputs, the later English and German puzzle inputs, and two Serbian inputs. Verify each additional language separately with its own held-out set.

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

Run one request per input per route so each result pairs with its baseline. The runner prepares cards
through the same code as Coach and keeps every prompt, answer and log. It stops when a service fails;
the same command then continues with the unfinished inputs.

```bash
uv run python -m scripts.measure_coach .phrase-gym-coach/<name>-<date> english claude
uv run python -m scripts.report_coach .phrase-gym-coach/<run> --blind .phrase-gym-coach/<review>
```

To measure another version, set `PYTHONPATH` to the `src` folder of its checkout and use another run
folder. Pass both folders to one report, so that the reviewer gets one mixed batch.

## Retention

Everything under `.phrase-gym-coach/` is disposable once its decision is recorded. Before deleting a
run, put its results, versions, defects and limits in the focused spec, and its inputs in the input
sets. Old answers and blind reviews are not archived: a new comparison rescores its baseline anyway.

## Blind review

Inspect every output yourself. A reviewer who did not write the code under test also judges the outputs blind in a fresh session. Give the reviewer only the `blind` folder, never the key beside it. Rescore the baseline in the same blind batch so both versions use one scale. Record material errors with quotes, cue quality from 1 to 5, help quality and a note.

## Usage and reporting

Sum uncached input, cache reads, cache writes and output tokens. Count reasoning or thinking inside output. The report reads them from the Codex and Claude transcripts; Gemini free reports none. Count every retry and report totals, per-call means, calls per request and elapsed time.

Report semantic review, software checks, token numbers and attended audio acceptance separately. Each implementation delivery requires the ordered [repository gate](../AGENTS.md#done-gate) and CI.
