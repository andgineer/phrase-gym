# Delivery ladder

The adult learner's goal is to bring useful expressions from courses and videos into their own speech. Daily and Extra provide repeatable bounded phrase recall with factual practice results, a streak and a forgiving weekly target. Coach prepares typed phrases and words into complete cards on the provider chosen in Settings. Richer content sources are planned below. The [practice and engagement decision](../decision-transfer-and-engagement.md) retains the behavior and evidence distinctions. Phrase recall is not freer speech; freer speech needs a distinct activity design before it can be scheduled or claimed.

Every stage preserves the learner's existing database and upgrades it in place under the [data compatibility rule](../architecture.md#releases-and-data-compatibility); stages use current import packages and need no support for older import formats.

## Coach as a background service

**Learner outcome:** pasted material is prepared after a restart or a closed terminal without starting Coach by hand.

Implement the [per-user Coach service commands](../architecture.md#package-and-commands): `phrase-gym-coach install` registers and starts Coach, and `phrase-gym-coach uninstall` removes the registration while preserving data. Verify startup, restart after a stop and removal on macOS launchd and Linux systemd user services; neither command requires the cloud `deploy` extra.

## Language line on every tab

**Learner outcome:** the learner sees and switches the learning language from any page and keeps the line limited to the languages they actually study.

Today the language buttons appear only on the Practice start screen, and the available languages are fixed in the client. Move the line above the content of every tab: Practice, Library, Coach and Settings. One button per shown learning language, the selected one highlighted. Pressing a button keeps the current tab and opens it in that language at its own bookmarkable address. Leaving an open card this way behaves like leaving it through a tab. Settings that apply to the whole profile stay global; the line only chooses the language the other tabs open in.

The line ends with a button that manages the languages:

- **Add** a language Phrase Gym supports that is not yet shown. There is no limit on shown languages. The line is designed for up to four, which fit a phone screen without scrolling; with more, the language buttons scroll sideways while the manage button stays in place. Supporting a new language at all belongs to [content extension](#extend-only-the-content-the-learner-next-needs).
- **Hide** a language. Its button leaves the line, and its phrases, lessons, schedule and Coach results stay intact; adding it back restores everything. At least one language stays shown.
- **Delete** a language only when it has no phrases. This removes its empty lessons and per-language practice state; completed practice facts remain in the streak, weekly target and Progress.

The shown languages are stored with the learner's other choices, so every device shows the same line. An address that names no language opens the first shown language. When implemented, update the [separate learning languages decision](../decision-personal-preferences.md#separate-learning-languages) and the [interface description](../architecture.md#application-boundary) to the new rule, which replaces the limit of three learning languages.

**Exit:** real-browser tests cover the line on every tab, a phone-width line with more than four languages scrolling sideways, adding, hiding, restoring and deleting an empty language, refusal to delete a language with phrases, and the fallback address.

## Extend only the content the learner next needs

**Learner outcome:** use the same workflow for another selected language or richer source material.

Choose one concrete need at a time: Serbian, or richer source material. English and German, with Russian help, are in place. Retain the complete-example import format and [chunk content decision](../decision-targeted-drilling.md#phrases). Verify that language's comprehension, prompts and one voice separately under the [Coach measurement rules](coach-implementation.md#measurement-and-qualification). A slot system or full dialogues require a demonstrated learning use, not parity with the prototypes.

**Exit:** one representative batch in the selected extension works through the existing complete loop. No all-language/platform matrix gates delivery.

## Add convenience after actual use

Choose improvements from observed friction: a launcher, simpler export/import, an explicit Recreate action for a card, or a button for the same stopped-app backup/restore. Keep the architecture small even in personal production use.

Cloud placement of Phrase Gym with Coach on the learner's laptop is planned after the local MVP under the [access boundary](../architecture.md#local-access-and-privacy). The packaged `phrase-gym deploy` command must use a versioned installed artifact without a source clone, following the [package boundary](../architecture.md#package-and-commands). Design remote access, authentication and the cloud provider deployment before that work; actual deployment requires the learner's explicit request. Multi-device sync, automatic speech assessment, a live AI conversation partner, memorized full-dialogue rehearsal and broad distribution are not scheduled work. Add other stages only when a concrete user need justifies them.

Qualify Linux browser media playback and recording under the [platform boundary](../architecture.md#application-boundary). Keep Linux server tests passing throughout; browser audio qualification is separate from server compatibility.

## Standing authorization for the local English demo

Existing authorization for routine local English preparation and Piper runs continues. Use existing authenticated access under the [provider selection](../architecture.md#coach-provider-selection), the normal user home, existing voice cache and private attempt storage. No repeated budget, temporary authentication environment or login approval is needed. Do not copy tokens or read repository .env files. Preparation payloads exclude recordings and application data; CLI execution uses the normal global user environment under the [access decision](../architecture.md#local-access-and-privacy).

Routine inspection of supplied external-AI material and local English synthesis is within the demo. The same authorization covers German preparation runs and German Piper synthesis, which the learner requested on 2026-11-25. Use the existing runtime bounds when running the prototype. The replacement needs bounded execution, limited output and explicit retry, not the old distributed accounting machinery. Do not bypass current counters or spin on quota/authentication failures.

The first MVP does not require a provider call. If actual model preparation is measured, inspect every output and retain separate fresh semantic review; normal configuration/skills may load and customization isolation is not claimed. The [Coach measurement rules](coach-implementation.md#measurement-and-qualification) apply these rules. Billable API access, switching outside the routing policy, broader unrequested experiments, source mutation, login automation, native permission dialogs and deployment remain outside authorization. Repository pushes follow the [standing delivery authorization](../../AGENTS.md#git-secrets-and-deployment).

## Delivery discipline

Use the [implementation handout](orchestration-handout.md) and the repository [done gate](../../AGENTS.md#done-gate). Tests establish software behavior, semantic review establishes the inspected content, and learner interaction establishes actual-device acceptance. Report these separately. Remove accepted work from this ladder; do not accumulate completed-stage logs or let optional later stages redefine the MVP.
