# Delivery ladder

Work in order. A request to implement the next plan takes the first remaining checkpoint and stops there.

## 2. Validate a real course import

### Checkpoint 2.2 — Validate the import guide on real material

Use a fresh session and one authorized course lesson. Follow the revised guide from source through import and practice. Verify [chunk boundaries, cue completions, hints, coverage and audio associations](../open-problems.md) against the original lesson. Preserve the [complete examples](../decision-targeted-drilling.md#phrases) and leave the source unchanged. Report software, content and attended checks separately.

## 3. Deploy only the Phrase Gym server alongside echo-words

### Checkpoint 3.1 — Enable private access to the server

Design and implement [private access to the hosted server](../architecture.md#shared-host-with-echo-words). Keep the existing Coach service on the learner's laptop and allow it to connect securely to the server from there. Preserve local use. In an isolated setup, verify that an authorized browser can practise and queue text while Coach is offline, that the laptop Coach completes the request on reconnect and that unauthorized access fails.

### Checkpoint 3.2 — Package the server and preserve the library

Implement [`phrase-gym deploy`](../architecture.md#package-and-commands) for the server and its built Vue client only. Use a versioned installed artifact without a source clone. Verify that deployment leaves Coach, its service registration, provider credentials and speech models on the laptop.

Rehearse moving a [stopped-app backup](../architecture.md#backup-and-restore) to a different data directory, including stored audio paths, and verify schedules, references and saved takes. Keep the original as a fallback.

Live deployment requires the learner's explicit request. Check memory and disk capacity before deploying. Afterwards, verify Phrase Gym's health and private access and confirm that echo-words still works at its original address.

## 4. Choose further improvements from everyday use

Schedule another checkpoint only when the learner identifies a concrete need. Candidates include **Recreate** for a card, per-language proficiency and a [stopped-app backup and restore](../architecture.md#backup-and-restore) button.

Qualify Linux browser playback and recording separately from [server compatibility](../architecture.md#application-boundary) when needed. Consider a Gemini subscription route only with access and [measured preparation quality](../decision-external-preparation-agent.md#preparation-by-provider).

Multi-device sync, automatic speech assessment, slot systems, memorized full-dialogue rehearsal and broad distribution remain unscheduled.

## Standing authorization for the local English demo

Routine inspection of supplied external-AI material and local English preparation and synthesis remain authorized. The same authorization covers German preparation and Piper synthesis as requested on 2026-11-25 and Serbian preparation and Piper synthesis as requested on 2026-12-11. Use existing authenticated access under the [provider selection](../architecture.md#coach-provider-selection), the normal user home, existing voice cache and private attempt storage. No repeated budget, temporary authentication environment or login approval is needed.

Follow the [access and privacy rules](../architecture.md#local-access-and-privacy). Run CLIs in the normal global user environment. Do not copy tokens or read repository `.env` files. Exclude recordings and application data from preparation payloads. Respect runtime bounds, output limits and counters. Keep retries explicit and do not spin on quota or authentication failures.

For real model measurements, follow the [Coach measurement rules](../coach-measurement.md). Normal user configuration and skills may load. Billable API access, switching outside the routing policy, broader unrequested experiments, source mutation, login automation, native permission dialogs and deployment remain outside authorization. Repository pushes follow the [standing delivery authorization](../../AGENTS.md#git-secrets-and-deployment).

## Delivery discipline

Follow the [implementation handout](orchestration-handout.md), [data compatibility rule](../architecture.md#releases-and-data-compatibility) and [done gate](../../AGENTS.md#done-gate). Preserve the learner's database in place and use the current import format. Remove accepted work from this ladder.
