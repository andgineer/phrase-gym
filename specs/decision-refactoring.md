# Refactoring rationale and scope

The goal is to make a learner action have one owner from start to finish.
Keep the current Vue interface, generated contract, SQLite schema, scheduling
policy and separation between server and Coach. Spend complexity where a
mistake can lose work, leave a microphone open or give inconsistent answers.

## Practice owns the transition, capture owns the take

A failed grade leaves the learner on a card where they can record again.
Retry can then advance directly through the practice request code, bypassing the
session that normally stops recording. The old sentence still owns the take.
If the last card disappears, the learner can lose the Stop control while recording
continues. A separate failure occurs on ordinary completion. The recorder stops,
but the desktop input track stays live because the application remains mounted.

These are different lifetimes. The session knows which card is displayed and
whether the learner is leaving. It should apply that decision to every transition.
The recorder knows when the encoder has finished. Keep [desktop input reuse and
touch release](decision-recording-and-comparison.md#browser-constraints) intact.
The reducer remains pure. Sharing the displayed card also keeps history playback
and capture tied to the same sentence without changing the grade target.

Browser storage introduces a third lifetime. A failed final journal write can
leave a usable checkpoint locked until the owning document closes. The lock is
per take, so unrelated recordings still work. Releasing it too early would let
another tab upload an unfinished take. Release it after the writer finishes,
even on failure. A zero-byte recording has nothing to recover and otherwise
becomes a permanent server refusal. The learner should see the capture error
once and retain control of any recoverable audio.

## Separate the submitted value from the editable value

A settings change can be reversed while the first request is in flight. Comparing
the reversal with the previous saved value drops it. The server can then store
autoplay on while the screen shows off and reports success. Comparing with the
acknowledgement keeps the latest edit authoritative. A second risk comes from
saving whole documents. Sync can refresh playback while leaving the open editor
stale, so a later edit silently restores another device's old limit. The editor
and playback need the same [refreshed settings](decision-online-only.md#stored-reads-and-sync).
This scope covers explicit refresh and local edits, without promising general
multi-device conflict resolution.

Coach has a similar timing issue but different intent. An acknowledgement of
one Send can erase the next phrase if it compares the live draft to itself.
Even identical text can refer to a different failed request. Preserve the
[submitted identity](architecture.md#coach-request-lifetime) separately from the
draft. Settings coalesces edits, whereas each deliberate Coach Send is distinct.
A shared form framework would obscure that difference.

## One database view per answer

A Library listing can read a phrase just before another tab deletes it, then
index an empty sentence list. Coach can read notices just before the final
rejection commits and count pending work just after it. The resulting empty inbox
with zero pending work can be reused for up to 24 hours. Each query is valid
alone. A deferred SQLite read transaction gives all parts of the answer one
consistent view while allowing writers to proceed under WAL. Reuse the existing
[database boundary](architecture.md#database-access) without adding polling or
a write lock.

Scheduling has a separate cost. A summary of 10,000 due rows issued 10,000
settings reads to resolve one timezone. Lesson summaries repeat the work and
selection can incur it while holding a write lock. Passing the zone into date
calculations makes their inputs explicit and keeps settings reads independent
of phrase count. A process-wide cache would risk using yesterday's preference
after the learner changes timezone.

## Share invariants, keep provider choices local

Qwen and StyleTTS install pinned files through nearly identical workflows.
Their checks already differ for a symlink at the model directory root. Both
verify file hashes. The reason to consolidate is to maintain one verification
and publication rule. Each backend still owns its revision, manifest, location
and [runtime constraints](coach-speech.md). A general speech plugin layer would
add complexity without helping either installer.

The CLI adapters also duplicate relative quota duration parsing and formatting.
Those calculations can be tested once. Provider-specific error recognition and
advice determine what Coach does next and must stay explicit. These changes
have no language-quality objective. Preserve prompts, model choices, provider
payloads and interpretation of card answers.

## Where to stop

The largest handwritten production Python and TypeScript modules measured 256
and 255 lines, close to the repository's 250-line target. No production module
justifies wholesale decomposition on size alone. The useful split is where two
paths enforce the same rule differently. Keep Extra and Daily under one owner
for request ordering and reconciliation. Keep publication and completion
transactions whole. A long Vue prop list alone does not justify a global store.

Add regression tests beside the workflow they exercise. Large test files such
as `test_card_checks.py` and `study.spec.ts` cover several groups of behavior.
Use focused suites for new cases and move related tests together when that
clarifies ownership. Avoid unrelated test reshuffling and line-count targets
as measures of success. The evidence of improvement is observable behavior,
bounded database work and one implementation of each shared rule.
