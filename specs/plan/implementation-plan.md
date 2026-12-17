# Delivery ladder

Work in order. A request to implement the next plan takes the first remaining checkpoint and stops there. The [improvement backlog](improvement-backlog.md) is outside this sequence.

## 2. Verify practice counts, course imports and Coach input

### Checkpoint 2.1 — Test practice counts after a missed week

Add a silent browser regression test against the real server and built client in Chromium and WebKit. Start with six new phrases and daily limits of one due and two new. Finish Daily by rating both new cards **Again**. Leave the Practice tab open in the background and advance the browser and server clocks by 14 days.

Return to the tab without reloading or pressing **Sync**. Verify that the old completion message clears and **Start** becomes available. The library has two due and four new phrases. The [counts above Start](../decision-transfer-and-engagement.md#practice-entry-and-todays-facts) should show **1 due** and **2 new**. Complete Daily and verify that it offers exactly those counts in any order.

### Checkpoint 2.2 — Validate the import guide on real material

Prefer an already imported lesson with access to the original course material. Otherwise use another authorized real lesson. In a fresh session, follow the [preparation guide](../../docs/includes/agent-add-phrases.md) from the original lesson through import and practice in an isolated Phrase Gym data directory. Leave the source and live library unchanged.

Check every source phrase for a useful target chunk, natural completed cues, competing answers and varied hints that help recall the exact wording. Verify complete coverage, preserve the [full examples](../decision-targeted-drilling.md#phrases) and confirm that each supplied recording stays with its original example. Report software, content and attended checks separately.

### Checkpoint 2.3 — Check a word from echo-words in Coach

Enter one word from echo-words with its original context in the [Coach field](../decision-external-preparation-agent.md#coach-page-typed-phrases-and-words). Check that the resulting card teaches the intended sense. Use an isolated library and leave echo-words unchanged.

## 3. Deploy only the Phrase Gym server alongside echo-words

### Checkpoint 3.1 — Support the existing Tailscale setup

Allow the laptop Coach to connect to the [configured Tailscale HTTPS address](../architecture.md#shared-host-with-echo-words). Update the server's Host and Origin checks to accept that exact address including its port. Preserve local use. Test rejection of an unexpected host, port or origin.

In an isolated setup, verify that the browser can practise and queue text while Coach is offline and that the existing laptop service processes the request on reconnect.

### Checkpoint 3.2 — Adapt the echo-words deployment code and rehearse migration

For [`phrase-gym deploy`](../architecture.md#package-and-commands), **copy and adapt the working code from [`../echo-words/tasks.py`](../../../echo-words/tasks.py) and its [deployment tests](../../../echo-words/tests/test_tasks.py)**. Do not reimplement the deployment workflow. Port the SSH helper, systemd unit and upload logic, Tailscale readiness check, service restart and bounded health check into `src/phrase_gym/deploy/`. Keep the packaged command independent of Invoke and the echo-words checkout.

Use Phrase Gym's own service, directories and ports. Add only its Tailscale Serve route. Skip host provisioning on the existing VM. Replace the remote checkout and build with installation of the versioned server, shared contracts, runtime dependencies and built Vue client. Verify that Coach, its service registration, provider credentials and speech models stay on the laptop.

Rehearse moving a [stopped-app backup](../architecture.md#backup-and-restore) to a different data directory, including stored audio paths, and verify schedules, references and saved takes. Keep the original as a fallback.

### Checkpoint 3.3 — Deploy and verify on the shared VM

**Live deployment requires the learner's explicit request.** Check available memory, disk space and ports. Confirm that Tailscale policy limits access to trusted devices. Deploy the server and migrate the library using the rehearsed procedure.

Verify server health, private access from the laptop and iPhone, and access to the migrated schedules and audio. Confirm that the laptop Coach connects and that echo-words still works at its original address.

## 4. Pronunciation error visualization

Follow the [pronunciation plan](pronunciation-error-visualization.md). First evaluate whether on-device analysis can reliably highlight a sound worth practising. Keep feedback optional and independent of recall ratings.

## Standing authorization for the local English demo

Routine inspection of supplied external-AI material and local English preparation and synthesis remain authorized. The same authorization covers German preparation and Piper synthesis as requested on 2026-11-25 and Serbian preparation and Piper synthesis as requested on 2026-12-11. Use existing authenticated access under the [provider selection](../architecture.md#coach-provider-selection), the normal user home, existing voice cache and private attempt storage. No repeated budget, temporary authentication environment or login approval is needed.

Follow the [access and privacy rules](../architecture.md#local-access-and-privacy). Run CLIs in the normal global user environment. Do not copy tokens or read repository `.env` files. Exclude recordings and application data from preparation payloads. Respect runtime bounds, output limits and counters. Keep retries explicit and do not spin on quota or authentication failures.

For real model measurements, follow the [Coach measurement rules](../coach-measurement.md). Normal user configuration and skills may load. Billable API access, switching outside the routing policy, broader unrequested experiments, source mutation, login automation, native permission dialogs and deployment remain outside authorization. Repository pushes follow the [standing delivery authorization](../../AGENTS.md#git-secrets-and-deployment).

## Delivery discipline

Follow the [implementation handout](orchestration-handout.md), [data compatibility rule](../architecture.md#releases-and-data-compatibility) and [done gate](../../AGENTS.md#done-gate). Preserve the learner's database in place and use the current import format. Remove accepted work from this ladder.
