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

## 1. Give every sentence its own answer and audio

Replace the old cue list in the Python contracts, database, Coach, import API and Vue
client. Regenerate the client types. Start a fresh bank in a separate directory with
fresh schedules. Leave the old database, audio and pending takes intact. No migration.

- One learning item holds one word sense, construction or chunk and one FSRS schedule.
- Each sentence card holds its complete spoken text, the parts to hide, the meaning,
  hints and its own reference recording. Derive every gap from that text,
  including gaps in separate places. Reject missing references or invalid gaps.
- Bind reveal, recording, upload, comparison and history to the selected sentence.
  Keep that choice on reload. Search all examples. Move or delete the item as a unit.

**Check** with “Please have the parcel ready by five **at the latest**” and “You'll
need to be out by noon **at the latest**”. The Library counts one item. Record both,
reload and replay each take against its own sentence, even if the first upload finished
late. Test both autoplay modes in muted Chromium and WebKit.

## 2. Make each cloze a small puzzle

Show one sentence, a separate meaning cue and one useful hint automatically. Remove
**New cue**, manual hint selection and repetitive instructions. Vary what is hidden.
Choose randomly among equally helpful hints, avoiding immediate repeats when possible.
One good hint is enough. Keep the same spoken answer for every variation.

| Practise | Easier puzzle | Full recall | Clue |
|---|---|---|---|
| German A1 word with article | Wo ist ___ Schl_____? | Wo ist _____? | Где ключ? · артикль + Sch… |
| Construction | She speaks neither French _____ Italian. | She speaks _____ French _____ Italian. | She doesn't speak either language · n… / n… |
| English B2+ chunk | I’m still on the _____ about moving. | I’m still _____ about moving. | Undecided · picture sitting between two gardens |

**Check** that the answers are **der Schlüssel**, **neither … nor** and **on the fence**.
Also hide connecting words in **take _____ _____ granted**, vary initial letters and
imagery, and keep **suggest + take** visible for **I _____ a break** when teaching
**suggest taking**. Every puzzle must work with Coach stopped.

## 3. Teach first, then schedule recall

Use the same four steps in Daily, Extra and Practice from the Library.

1. **Discover.** Show the full example, highlighted target and meaning. Listen and mirror.
2. **Reconstruct.** Solve an easier puzzle, reveal and mirror. Use **Continue** for
   both learning steps. Neither affects FSRS or the daily counts.
3. **Recall.** After another item when possible, hide the whole target. Keep enough
   clues to identify it. Reveal and rate the original attempt. This starts FSRS.
4. **Retain.** When FSRS brings the item back after success, vary the sentence and
   gradually reduce help. After **Again**, restore an easier puzzle before the next
   due recall. Change the support if misses repeat.

Count each item once, regardless of sentence count. Only its first eligible rating
each learning day updates FSRS. Keep interval previews in sync with that calculation.

**Check** that a single new item works without waiting. Resume the same puzzle after
interruption. Skip, retries and extra recordings never add a grade. With six new items,
set daily limits of one due and two new. Grade two **Again**. Leave Practice in the
background and advance browser and server clocks 14 days. Return without reload or
Sync. **Start** must offer and deliver **1 due and 2 new** from two due and four new.

## 4. Have Coach and course imports produce these cards

Apply the same [authoring rules](../decision-targeted-drilling.md) to Coach prompts,
validators and the [import guide](../../docs/common/agent-add-phrases.md). Pick the
reusable target first. Write two or three short, different spoken examples when useful.
Keep one if it is the only strong example. Separate different meanings of the same word.
Use Russian support for German A1 and English support for English B2+.

Try each front before seeing the answer. If “I think”, “I believe” and “I would say”
all fit, improve the clue or rewrite the sentence. Synthesize each final sentence
separately. Reuse source audio only for its exact original. Publish the whole batch
together. Fix a failed batch and retry without duplicating items.

**Check** real Coach output with [blind review](../coach-measurement.md). Submit a
contextual word from echo-words and import a real course lesson with original audio.
Inspect every result for natural speech, answerability, appropriate support and exact
reference text. Fix the causes of bad cards before rebuilding the bank.

## 5. Rebuild the whole phrase bank

Inventory all existing lessons and targets by language. Reprepare them from the
read-only sources with the new rules. Preserve attribution and lesson membership.
Reconcile every source item with its new cards. Recover missing source material or
resolve rejected entries before declaring coverage complete. Verify all text and audio
links, then practise real items from each collection over simulated review days.
Update the learner guides and screenshots.

**Check** that the installed app opens the populated bank, every sentence has playable
audio, every schedule starts fresh and a backup restores the same library. Run review
checks on a copy so test grades never enter the learner's bank.

## 6. Put the rebuilt app into daily use

Use the [deployment command](../architecture.md#deployment) with explicit deployment
authorization. Back up the existing installation and drain pending uploads first.
Extend the command to install the verified bank alongside the current one. Check
the new bank, switch to it and keep the previous installation available for rollback.
Install the matching laptop Coach. Verify the private address, service health, library
counts, audio and backups.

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
