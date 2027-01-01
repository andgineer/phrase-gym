# Refactoring rationale and scope

Refactor to make the code simpler: one owner per rule, no copied workflows and focused modules.
Fix bugs a learner can notice. Leave theoretical failures alone when they are very rare and
recover by themselves. The Vue interface, database schema, scheduling policy and the separation
of server and Coach are not refactoring targets.

## Rules

**The practice session owns every card change.** Grading, Retry, deletion and running out of cards
all finish the current take before the card changes. Otherwise a recording can outlive the screen
that holds its Stop button. Leaving practice also closes the microphone. Between cards a desktop
input stays open for the [Bluetooth reason](decision-recording-and-comparison.md#browser-constraints).

**A settings save carries only what the learner changed.** Each device may hold an old copy of the
settings because [stored reads](decision-online-only.md#stored-reads-and-sync) are reused. Sending the
whole copy would silently undo changes made on another device. Refreshing more often would cost
requests and still leave a gap. The server combines the change with its current settings and
validates the result. If two devices change the same setting, the last one wins.

**An answer is compared with what was sent, not with what is on screen.** The learner can keep
typing or switching while a request runs. Settings then sends the remaining difference. Coach keeps
the new text, because each Send is a [separate request](architecture.md#coach-request-lifetime).
This difference in intent is why the two do not share a form framework.

**An answer built from several queries reads one database snapshot.** A deletion or a Coach result
saved between the queries cannot then produce a contradictory answer. This takes no write lock.

**Date calculations receive the timezone as an input.** One operation resolves it once, so its cost
does not grow with the library. A process-wide cache is excluded because it could outlive a
timezone change.

**Voices share installation, providers share parsing.** Verifying and publishing a pinned model is
one rule for every voice. Reading CLI output and reset durations is one rule for every provider.
Revisions, error patterns and advice stay with the voice or provider they describe, without a
general plugin layer.

## Where to stop

The code has no oversized modules to break up: handwritten production files stay near the
[250-line target](../AGENTS.md#architecture-and-file-structure). Split a file when it holds two
responsibilities, not to reach a number.

Leave these as they are:

- The repeated constructors of the practice services. A base class would couple separate workflows
  to save a few lines.
- The Qwen and StyleTTS runtime installers. Their steps differ where it matters.
- Daily and Extra request ordering in one composable, and whole publication and completion
  transactions.
- The long property list of the practice card. It does not justify a global store.
- A take whose final write fails in browser storage. Its last checkpoint is recovered when the app
  is next opened after the original page closes.
