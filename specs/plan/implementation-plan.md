# Delivery ladder

Work in order. A request to implement the next plan takes the first remaining checkpoint and stops there.

## 1. Fix Coach resubmission and correct the guides

### Checkpoint 1.1 — Start fresh on every Coach submission

Each deliberate **Send** starts fresh with the current language choices and destination. Delete [finished Coach requests](../architecture.md#coach-request-lifetime) immediately. Apply the [exact card comparison](../decision-external-preparation-agent.md#results-in-coach) only at publication. Keep every distinct card for the same word.

- Upgrade existing databases in place. Remove finished Coach requests, including those whose cards are gone. Preserve unfinished work, actionable failures, visible notices, external imports, lessons, cards, schedules, practice history and audio.
- Cover the regression with a card prepared with **Help in Russian** off. Turn it on, delete the card, resend the same text and verify that Coach receives the new choice. Also check a native-language change, a different destination and deletion through a lesson.
- Send the same word twice while work is pending and again with a card in the Library. Verify that even a change to one cue or explanation allows both cards to coexist with independent schedules and recordings.
- Check exact matches across lessons and with different reference audio. Concurrent publication of identical cards must leave one copy and no orphaned audio. Never merge or remove existing cards.
- Verify immediate cleanup, rollback, restart, corrections, rejections, retry after service failure and late results from a previous submission. Exercise the learner workflow in the browser with fake providers and silent audio. Update the contracts, tests and submission guidance for learners and external agents together.

### Checkpoint 1.2 — Correct multilingual preparation guidance

Update the [external-agent guide](../../docs/includes/agent-add-phrases.md#schema) and [learner guide](../../docs/src/en/importing-phrases.md). Use the catalog from `GET /api/languages` and the learner's current translation choices from `GET /api/settings`. Cover lesson selection and voice choice beyond English and German. Verify that an agent can determine the correct language fields for Serbian and for a learner who has changed the defaults.

## 2. Verify Serbian cards and a real course import

### Checkpoint 2.1 — Assess Serbian card quality

Use a held-out set of Serbian words and expressions in Latin and Cyrillic under the [Coach measurement rules](../coach-measurement.md). Review comprehension, cues, corrections and help. Verify one batch through practice and scheduled recall. Assess the Piper voice separately with the learner. Address concrete defects found in the sample.

### Checkpoint 2.2 — Validate the import guide on real material

Use a fresh session and one authorized course lesson. Follow the revised guide from source through import and practice. Verify [chunk boundaries, cue completions, hints, coverage and audio associations](../open-problems.md) against the original lesson. Preserve the [complete examples](../decision-targeted-drilling.md#phrases) and leave the source unchanged. Report software, content and attended checks separately.

## 3. Design a small freer-speaking exercise

### Checkpoint 3.1 — Design one independent response

Describe one situation in which the learner composes a reply in their own words. Specify what they see before speaking, how they can review the reply and how the activity ends. Include an example where a different expression fits better. Keep participation optional and outcomes separate from FSRS. Stop at a worked design for review. [Evidence and limits](../research/automatic-use.md#design-implication) guide the design.

## 4. Choose further improvements from everyday use

Schedule another checkpoint only when the learner identifies a concrete need. Candidates include **Recreate** for a card, per-language proficiency, a launcher, simpler export/import and a [stopped-app backup and restore](../architecture.md#backup-and-restore) button.

- Qualify Linux browser playback and recording separately from [server compatibility](../architecture.md#application-boundary) when needed. Consider a Gemini subscription route only with access and [measured preparation quality](../decision-external-preparation-agent.md#preparation-by-provider).
- If private access from the learner's machine proves insufficient, design [remote access and authentication](../architecture.md#local-access-and-privacy) and choose a cloud provider. Coach stays on the laptop. The [packaged `phrase-gym deploy` command](../architecture.md#package-and-commands) must use a versioned installed artifact without a source clone. Actual deployment requires the learner's explicit request.

Multi-device sync, automatic speech assessment, a live AI conversation partner, slot systems, memorized full-dialogue rehearsal and broad distribution remain unscheduled.

## Standing authorization for the local English demo

Routine inspection of supplied external-AI material and local English preparation and synthesis remain authorized. The same authorization covers German preparation and Piper synthesis as requested on 2026-11-25 and Serbian preparation and Piper synthesis as requested on 2026-12-11. Use existing authenticated access under the [provider selection](../architecture.md#coach-provider-selection), the normal user home, existing voice cache and private attempt storage. No repeated budget, temporary authentication environment or login approval is needed.

Follow the [access and privacy rules](../architecture.md#local-access-and-privacy). Run CLIs in the normal global user environment. Do not copy tokens or read repository `.env` files. Exclude recordings and application data from preparation payloads. Respect runtime bounds, output limits and counters. Keep retries explicit and do not spin on quota or authentication failures.

For real model measurements, follow the [Coach measurement rules](../coach-measurement.md). Normal user configuration and skills may load. Billable API access, switching outside the routing policy, broader unrequested experiments, source mutation, login automation, native permission dialogs and deployment remain outside authorization. Repository pushes follow the [standing delivery authorization](../../AGENTS.md#git-secrets-and-deployment).

## Delivery discipline

Follow the [implementation handout](orchestration-handout.md), [data compatibility rule](../architecture.md#releases-and-data-compatibility) and [done gate](../../AGENTS.md#done-gate). Preserve the learner's database in place and use the current import format. Remove accepted work from this ladder.
