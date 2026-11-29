# Coach implementation plan

The learner pastes a word or phrase, optionally with its source sentence, or pastes the sentence itself. Coach prepares English and German cards automatically, German with Russian help.

The [preparation decision](../decision-external-preparation-agent.md#preparation-by-provider) fixes the models. Paid subscriptions keep `claude-opus-5-5` and `gpt-6.1-sol` at medium effort: prepare, then at most two review→revise rounds. Gemini free recognizes the input in one `gemini-3.8-flash-low` call, and the program builds basic practice. Token savings come from how Coach calls the strong models. Never move writing or checking to weaker models; branch `coach-plan-trial` shows that this loses card quality.

## 1. Decide the Claude token rise from the global CLI environment

Running Claude preparation on the learner's global CLI environment raised the 12 English inputs from 652,522 to 1,262,790 tokens (about 54k to 105k per card) with the same 10 cards; Codex fell from 603,986 to 524,546. Single-call checks put most of the rise on Claude's full built-in tool set. The learner chooses one:

- **Leave as is:** about 105k tokens per card on Claude.
- **File-reading tool only on Claude:** an estimated ~75k per card; re-measure the 12 inputs before adopting it.
- **Restore the former Claude restrictions:** about 54k per card, with Coach-only containment back.

The run, its blind set and the single-call checks are in `.phrase-gym-coach/provider-select-20261128`.

## Measurement and qualification

- **Inputs.** For English, use the 12 held-out inputs listed in `.phrase-gym-coach/compare-20261125/harness.py`. For German, use the held-out set fixed on 2026-11-26 in `.phrase-gym-coach/german-step-20261126/held-out-set.json`; never use it while editing prompts. Run one request per input per route, so every result pairs with its baseline. Reuse `harness.py` and `analyze.py` from `.phrase-gym-coach/provider-select-20261128`, which build each paid route as Coach does, and `gemini_harness.py` from `.phrase-gym-coach/german-step-20261126`. Write each new run to its own dated folder under `.phrase-gym-coach/`.
- **Tokens.** Total tokens = uncached input + cache read + cache write + output, with reasoning or thinking counted inside output. Codex usage comes from `--json` events, which the harness adds without changing the prompt, model or effort. Claude usage comes from its JSON envelope. Count every retry, and report sums, per-call means, calls per request and elapsed time.
- **Blind review.** A fresh reviewer, in a new session with an exact model ID and effort, judges the outputs blind, with arm identities kept in a separate key. The reviewer must not have written the code under test. Use the rubric of `semantic-review.json`: material error with a quote, cue quality from 1 to 5, help quality and a note. Rescore the baseline outputs in the same blind batch so that both arms use one scale. Inspect every output yourself as well.
- **Reporting.** Report semantic review, software checks, token numbers and attended audio acceptance separately. Every implementation step passes the ordered [repository gate](../../AGENTS.md#done-gate) and CI.
- **Authorization.** Real calls use subscription or free access only, under the [standing authorization](implementation-plan.md#standing-authorization-for-the-local-english-demo), with no API keys and no paid fallback.
- **Other languages.** Keep [later language rollout](implementation-plan.md#5-extend-only-the-content-the-learner-next-needs), such as Serbian, separate from these English and German checks.
