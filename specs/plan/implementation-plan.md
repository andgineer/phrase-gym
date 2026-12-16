# Delivery ladder

## Validate the next batch

Choose one of these checks based on what the learner wants to practise next.

- **Serbian card quality** — Assess comprehension, cues and help on a held-out Serbian set under the [Coach measurement rules](../coach-measurement.md). Check one reference voice separately with the learner.
- **Richer source material** — Try a representative course or video batch using the [complete-example format](../decision-targeted-drilling.md#phrases). Check [content quality and source coverage](../open-problems.md) while preserving the source examples and their matching audio.

Finish when one representative batch works from preparation through spoken practice and scheduled recall. Report [outstanding acceptance checks](../open-problems.md) separately. There is no requirement to qualify every language or platform.

## Later work

- Choose a launcher, simpler export/import, **Recreate** for a card or a [stopped-app backup and restore](../architecture.md#backup-and-restore) button only when actual use reveals a need.
- Qualify Linux browser playback and recording separately from [server compatibility](../architecture.md#application-boundary).
- Before hosting Phrase Gym in the cloud with Coach on the learner's laptop, design [remote access and authentication](../architecture.md#local-access-and-privacy) and choose a deployment provider. The [packaged `phrase-gym deploy` command](../architecture.md#package-and-commands) must use a versioned installed artifact without a source clone. Actual deployment requires the learner's explicit request.

[Freer speaking](../decision-transfer-and-engagement.md#daily-and-extra-phrase-recall) needs its own activity design before scheduling. Slots or dialogues require a demonstrated learning use. Multi-device sync, automatic speech assessment, a live AI conversation partner, memorized full-dialogue rehearsal and broad distribution remain unscheduled.

## Standing authorization for the local English demo

Routine inspection of supplied external-AI material and local English preparation and synthesis remain authorized. The same authorization covers German preparation and Piper synthesis as requested on 2026-11-25 and Serbian preparation and Piper synthesis as requested on 2026-12-11. Use existing authenticated access under the [provider selection](../architecture.md#coach-provider-selection), the normal user home, existing voice cache and private attempt storage. No repeated budget, temporary authentication environment or login approval is needed.

Follow the [access and privacy rules](../architecture.md#local-access-and-privacy). Run CLIs in the normal global user environment. Do not copy tokens or read repository `.env` files. Exclude recordings and application data from preparation payloads. Respect runtime bounds, output limits and counters. Keep retries explicit and do not spin on quota or authentication failures.

For real model measurements, follow the [Coach measurement rules](../coach-measurement.md). Normal user configuration and skills may load. Billable API access, switching outside the routing policy, broader unrequested experiments, source mutation, login automation, native permission dialogs and deployment remain outside authorization. Repository pushes follow the [standing delivery authorization](../../AGENTS.md#git-secrets-and-deployment).

## Delivery discipline

Follow the [implementation handout](orchestration-handout.md), [data compatibility rule](../architecture.md#releases-and-data-compatibility) and [done gate](../../AGENTS.md#done-gate). Preserve the learner's database in place and use the current import format. Remove accepted work from this ladder.
