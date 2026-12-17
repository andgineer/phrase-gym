# Pronunciation error visualization

Help the learner hear and retry one difficult sound while rehearsing a revealed answer. The [delivery ladder](implementation-plan.md#4-pronunciation-error-visualization) sets the order of work.

## Where analysis runs

Prefer analysis in the browser so pronunciation checks can work with the laptop off. If the feature needs background processing that would exceed the [shared Oracle Free Tier VM's capacity](../architecture.md#shared-host-with-echo-words), implement that work in Coach on the learner's laptop. Keep heavy models and processing off the VM.

When a check requires Coach, the web app offers **Check pronunciation** only while it can reach Coach over Tailscale through the Phrase Gym API. If the connection drops during a check, discard the pending check and leave recording, replay and practice available. Do not queue the check for later.

## Checkpoint 4.1 — Test whether the highlights are trustworthy

Start with English in an isolated browser prototype. Evaluate [Pronunciada](https://github.com/moglearn/pronunciada) first. Consider [OpenPronounce](https://openpronounce.github.io/) if the first candidate falls short. Check the licenses and pin the exact library and model versions used. Identify any processing that requires Coach. Keep text and audio out of external services and the card preparation workflow.

Use licensed, human-annotated recordings of short phrases. Include acceptable pronunciations, common sound substitutions, omitted sounds, natural reductions and different accents. Include silence, noise and readings of the wrong sentence to test when feedback should be withheld. Keep private learner recordings out of fixtures and logs.

- Set the rule for showing a highlight before evaluating held-out examples. Compare the highlights with human annotations. Report correct and false highlights, missed errors and cases where the tool declined to judge. Inspect false alarms and check that word clips preserve the whole word.
- Measure download size, memory, initial load and repeat analysis time. Check whether analysis interrupts recording or playback. Report attended Safari and iPhone checks separately from silent browser tests.
- Show representative successes and failures. Recommend proceeding only if highlights are useful enough to guide a retry without routinely flagging acceptable speech. If the evidence is weak, keep ordinary comparison and explain the limits.

Stop with a feasibility recommendation. This checkpoint makes no changes to the practice card.

## Checkpoint 4.2 — Offer an optional check after Reveal

Proceed only if the English trial supports it. Preserve the [recording and replay controls](../decision-recording-and-comparison.md#observable-behavior) and the [original recall rating](../decision-core-trainer.md#independent-recall).

1. After **Reveal**, the learner records the complete displayed answer and selects **Check pronunciation**. Use the latest complete take recorded on the answer side. A front-side attempt may contain only the missing chunk or a different cue sentence, so it cannot be judged against the full reference.
2. Highlight one word and mark the sound to check with both text and color. For “I think we should reconsider,” the learner might see **think** with **th** underlined and “Listen to /θ/.” Avoid guessing which sound the learner substituted.
3. Tapping the word plays it from the existing reference and then from the learner's take. Use the [word replay approach](https://github.com/moglearn/pronunciada/blob/main/docs/PRACTICE_LOOP.md) with a little audio on either side. The learner can record again or continue immediately.

If the wording or timing is uncertain, offer ordinary full playback without marking an error. Distinguish “No clear issue found” from “Couldn’t check this recording.” Load and run analysis only on request. Keep the existing private recording save path. Saving, rating and skipping must never wait for analysis.

Verify in silent real-browser tests that a new take or navigation discards stale results, an unavailable model leaves practice usable, and checking or retrying never changes grades, FSRS or practice counts. If analysis requires Coach, verify that the control is unavailable when Coach is offline, a disconnect cancels an active check and reconnecting allows a new check.

Confirm the highlights and replay by listening on real devices with the learner. Evaluate German separately before extending support.
