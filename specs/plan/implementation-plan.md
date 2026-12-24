# Delivery ladder

Work in order. A request to implement the next plan takes the first remaining checkpoint and stops there. The [improvement backlog](improvement-backlog.md) is outside this sequence.

## 1. Build progressive practice and speech mirroring

Follow the [progressive practice plan](progressive-practice.md) in order. Start with
one spoken sentence that stays identical through recall, reveal and comparison.
Keep the existing FSRS algorithm, Anki-style rating buttons with interval previews,
recording and autoplay controls throughout.

## 2. Verify practice and rebuild the learning bank

### Checkpoint 2.1 — Test practice counts after a missed week

Add a silent browser regression test against the real server and built client in Chromium and WebKit. Start with six new learning items, each with two sentences and daily limits of one due and two new. Finish Daily by completing study and reconstruction, then rating both new items **Again**. Leave the Practice tab open in the background and advance the browser and server clocks by 14 days.

Return to the tab without reloading or pressing **Sync**. Verify that the old completion message clears and **Start** becomes available. The library has two due and four new phrases. The [counts above Start](../decision-transfer-and-engagement.md#practice-entry-and-todays-facts) should show **1 due** and **2 new**. Complete Daily and verify that it offers exactly those counts in any order.

### Checkpoint 2.2 — Validate the import guide on real material

Prefer an already imported lesson with access to the original course material. Otherwise use another authorized real lesson. In a fresh session, follow the [preparation guide](../../docs/common/agent-add-phrases.md) from the original lesson through import and practice in an isolated Phrase Gym data directory. Leave the source and live library unchanged.

Check every source phrase for a useful target chunk, natural completed cues, competing answers and [clues that identify the target](../decision-targeted-drilling.md#puzzles-and-hints). Verify complete coverage and confirm that each supplied recording stays with its original example. Include competing negotiation openers and an original recording. Report software, content and attended checks separately.

### Checkpoint 2.3 — Check a word from echo-words in Coach

Enter one word from echo-words with its original context in the [Coach field](../decision-external-preparation-agent.md#coach-page-typed-phrases-and-words). Check that the resulting card teaches the intended sense. Use an isolated library and leave echo-words unchanged.

### Checkpoint 2.4 — Rebuild the learning bank and check it as a learner

Resolve the lesson and typed-word findings before expanding to the remaining authorized
material. Reprepare from read-only sources, preserving attribution. Account for every
source item, flag unavailable originals and explain withheld material. Check that no
old schedule or grade seeds the fresh bank.

**Accept when** every published exercise passes the text and reference checks, lesson
and item counts reconcile, and representative reviews work across later learning days.
Report content coverage separately from attended listening. With the learner, check
natural phrasing, stress, pitch, rhythm and ease of mirroring on the usual headset.
Record any unresolved sound or device checks. Rebuilding in isolation grants no permission to replace live data or deploy.

## 3. Accept the shared host on the iPhone

The server and library run on the [shared host](../architecture.md#shared-host-with-dinary), and the laptop Coach connects to it. On the iPhone, open the private address, add it to the Home Screen, and check a reference, a new recording and its playback after reload. Send one text to Coach and practise the resulting card.

## 4. Pronunciation error visualization

Follow the [pronunciation plan](pronunciation-error-visualization.md). First evaluate whether on-device analysis can reliably highlight a sound worth practising. Keep feedback optional and independent of recall ratings.

## Standing authorization for the local English demo

Routine inspection of supplied external-AI material and local English preparation and synthesis remain authorized. The same authorization covers German preparation and Piper synthesis as requested on 2026-11-25 and Serbian preparation and Piper synthesis as requested on 2026-12-11. Use existing authenticated access under the [provider selection](../architecture.md#coach-provider-selection), the normal user home, existing voice cache and private attempt storage. No repeated budget, temporary authentication environment or login approval is needed.

Follow the [access and privacy rules](../architecture.md#local-access-and-privacy). Run CLIs in the normal global user environment. Do not copy tokens or read repository `.env` files. Exclude recordings and application data from preparation payloads. Respect runtime bounds, output limits and counters. Keep retries explicit and do not spin on quota or authentication failures.

For real model measurements, follow the [Coach measurement rules](../coach-measurement.md). Normal user configuration and skills may load. Billable API access, switching outside the routing policy, broader unrequested experiments, source mutation, login automation, native permission dialogs and deployment remain outside authorization. Repository pushes follow the [standing delivery authorization](../../AGENTS.md#git-secrets-and-deployment).

## Delivery discipline

Follow the [implementation handout](orchestration-handout.md), [data compatibility rule](../architecture.md#releases-and-data-compatibility) and [done gate](../../AGENTS.md#done-gate). Use a separate data directory for the fresh bank. Keep the original database, audio and recordings intact. Remove accepted work from this ladder.
