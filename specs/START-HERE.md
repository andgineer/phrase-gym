# Phrase Gym developer guide

Phrase Gym helps an adult bring useful expressions from courses and videos into their own speech. This directory holds product decisions, engineering constraints and remaining work. Code, tests and generated contracts describe the implementation. Existing prototype behavior is not automatically a requirement.

For a checkout, start with [development and releases](development.md), including the [HTTP API](development.md#http-api). For installation and everyday practice, see the [learner guide](../docs/src/en/index.md).

## Design decisions and plans

1. [Research basis and limits](research/README.md): which findings support the learning loop, and what remains an inference.
2. [Content and active-use goal](decision-targeted-drilling.md) covers useful expressions and word senses.
3. [Observable learning loop](decision-core-trainer.md): retrieval from the first attempt, feedback, honest rating and scheduled return.
4. [Extra practice and adult engagement](decision-transfer-and-engagement.md) covers bounded recall, streaks and a forgiving weekly target.
5. [Recording and saved replay](decision-recording-and-comparison.md): preserve the working Vue audio behavior.
6. [Material preparation](decision-external-preparation-agent.md), [speech runtimes](coach-speech.md), [provider selection](architecture.md#coach-provider-selection) and [Coach measurement rules](coach-measurement.md). Read the [current Coach quality release decision](decision-coach-quality.md) before changing or releasing Coach.
7. [Language choices](decision-personal-preferences.md) and [application availability](decision-online-only.md).
8. [Small application architecture](architecture.md): lightweight Phrase Gym, separate Coach, SQLite and stopped-app backup/restore.
9. [Remaining work](plan/implementation-plan.md) and [unscheduled improvements](plan/improvement-backlog.md).

[Agent instructions](../AGENTS.md) and the [implementation handout](plan/orchestration-handout.md) govern delivery. [README](../README.md) introduces the project. Keep only remaining work in the plan.
