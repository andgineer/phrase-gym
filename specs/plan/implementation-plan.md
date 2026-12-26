# Phrase Gym implementation ladder

**Finish line.** Open Phrase Gym with the rebuilt library. Learn an expression, solve a
cloze, say the whole sentence, then compare your recording with that exact sentence.
On a later day, recall the expression in another situation. Adding a word in Coach
or importing a lesson gives you the same experience.

Work down the numbered steps. For “implement the next step”, do the first remaining
one. For “implement the ladder”, continue through the last step. Each step includes
its tests and the [repository checks](../../AGENTS.md#done-gate). Remove completed
steps. Use the real app throughout.

**Keep unchanged** the Vue layout, microphone, recording history, Ref / Mine / Compare,
both autoplay modes, FSRS algorithm and **Again / Hard / Good / Easy** buttons with
their interval previews. Grade memory only. The learner can mirror pitch, stress,
rhythm and intonation as often as they like. Keep the [playback sequence](../decision-recording-and-comparison.md#observable-behavior)
for both settings.

## 5. Rebuild the whole phrase bank

Inventory all existing lessons and targets by language. Reprepare them from the
read-only sources with the new rules. Preserve attribution and lesson membership.
Reconcile every source item with its new cards. Recover missing source material or
resolve rejected entries before declaring coverage complete. Verify all text and audio
links, then practise real items from each collection over simulated review days.
Update the learner guides and screenshots.

**important** use GPT-6.3 Astra High for the rebuild. Do not do the job by yourself.

**Check** that the installed app opens the populated bank, every sentence has playable
audio, every schedule starts fresh and a backup restores the same library. Run review
checks on a copy so test grades never enter the learner's bank.

## 6. Put the rebuilt app into daily use

Use the [deployment command](../architecture.md#deployment) with explicit deployment
authorization. Back up the existing installation and drain pending uploads first.
Extend the command to install the verified bank alongside the current one. Today it
reuses the server's data folder, so the new version would refuse the old library and
the service would stay down. Give the new bank its own backup destination: thinning a
shared one would delete the old bank's snapshots. Check the new bank, switch to it and
keep the previous installation available for rollback. Install the matching laptop Coach.
Verify the private address, service health, library counts, audio and backups.

**Finish** with the learner on the usual headset and iPhone Home Screen. Add a word
through Coach, study it, record the full sentence and compare it in both autoplay
modes. Listen for natural phrasing and intonation. Reload, replay the saved take,
rate the item and verify the scheduled return. Repeat with a rebuilt course card.

## Standing authorization for the local English demo

Routine inspection of supplied external-AI material, local English preparation and
synthesis, and German and Serbian preparation and Piper synthesis remain authorized.
Use the existing login, voice cache and [provider rules](../architecture.md#coach-provider-selection).
No repeated budget, temporary authentication workspace or login approval is needed.
Follow the [privacy rules](../architecture.md#local-access-and-privacy) and
[Coach measurements](../coach-measurement.md) from the first model change. Keep
sources read-only, learner data and recordings out of provider requests, and retries
bounded. Use free or subscription access only.
