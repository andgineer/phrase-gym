# Phrase Gym decisions

Phrase Gym helps an adult bring useful expressions from courses and videos into their own speech. Specs describe the intended product. Code, tests and operational docs describe what currently runs. Existing prototype behavior is not automatically a requirement.

Read in this order:

1. [Research basis and limits](research/README.md): which findings support the learning loop, and what remains an inference.
2. [Content and active-use goal](decision-targeted-drilling.md) covers useful expressions and word senses.
3. [Observable learning loop](decision-core-trainer.md): retrieval from the first attempt, feedback, honest rating and scheduled return.
4. [Extra practice and adult engagement](decision-transfer-and-engagement.md) covers bounded recall, streaks and a forgiving weekly target.
5. [Recording and saved replay](decision-recording-and-comparison.md): preserve the working Vue audio behavior.
6. [Preparation and speech](decision-external-preparation-agent.md), [provider selection](architecture.md#coach-provider-selection) and [Coach measurement rules](coach-measurement.md). Read the [current Coach quality release decision](decision-coach-quality.md) before changing or releasing Coach.
7. [Language choices](decision-personal-preferences.md) and [application availability](decision-online-only.md).
8. [Small application architecture](architecture.md): lightweight Phrase Gym, separate Coach, SQLite and stopped-app backup/restore.
9. [Remaining work](plan/implementation-plan.md) and [unscheduled improvements](plan/improvement-backlog.md).

[Agent instructions](../AGENTS.md) and the [implementation handout](plan/orchestration-handout.md) govern delivery. [README](../README.md) introduces the project. The [installation guide](../docs/src/en/installation.md) covers launch and setup. Keep decisions and [development operations](development.md) here, user and external-agent guidance in `docs/src/`, and only remaining work in the plan.
