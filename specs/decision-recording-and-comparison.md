# Recording, comparison and saved replay

Mirroring is a learning goal in its own right. The learner can imitate pitch, emphasis,
rhythm, intonation and connected speech even after remembering every word. Preserve the
Vue recorder, playback controls, autoplay preferences and browser-specific behavior.
Each take belongs to the [exact sentence](decision-targeted-drilling.md#one-sentence-per-card)
shown at capture. Always use that sentence's reference for comparison, including in
history and after another example of the item has appeared. Repetition never grades
memory. Study and reconstruction support the same mirroring without a rating.
**Continue** on an ungraded step follows the same capture retention and playback
cancellation rules as advancing after a rating.

## Observable behavior

- **Play reference on Reveal** is a profile setting that starts off. When enabled, a successful press of **Reveal** plays the displayed card’s reference once, with the regular playback controls and cancellation rules. Resuming a revealed card or revisiting it in history stays quiet.
- Recording is optional in study, independent recall and free rehearsal. Silent self-check never asks for microphone access. Start and stop are explicit learner actions; no voice detector or automatic speech grade is required.
- After stopping, retain the final encoder output durably in the browser before navigation; upload continues independently of card navigation or rating, with pending/error recovery. Keep the prominent microphone on the answer side after reveal and before rating for supported rehearsal; a successful rating or Skip advances immediately. If rating or Skip is pressed during capture, stop capture and retain the complete take locally before saving the action and advancing. Upload continues without blocking navigation. Each take has a stable identity and may upload after rating, Skip or leaving through a tab to its original sentence; the upload never changes practice state. Each saved take carries the sentence identity, mode, stage, visible puzzle, clue and answer snapshots. If its item was deleted, the upload fails clearly and the pending local take remains recoverable until explicitly discarded. Rating or Skip cancels old-card playback before navigation; late events cannot start it on a new card.
- Stopping a complete take with the microphone on a hidden-answer front automatically reveals the answer. With **Play reference on Reveal** on, stopping plays only the new take on either side. With the setting off, stopping plays the complete reference followed by the complete learner take. After the learner presses **Ref** on that card’s answer side, they hear only each new take until the next card. **Compare** always plays the reference first, and either clip can be replayed separately. Failed or interrupted capture does not automatically reveal or start playback. Only one playback runs at a time.
- The microphone stays available when revisiting a phrase in the session, including after grading.
  Each new take and its comparison belong to the displayed sentence. Saved grades remain locked.
  Replaying or recording again cannot change which response the learner is grading. Every take remains a separate recording, including imperfect or supported repetitions. There is no Save button and no automatic expiry.
- Keep save indicators hidden during routine capture and the first upload. After a retryable save failure, state how many retained recordings could not be saved, confirm that their audio remains on the device and offer **Retry save**. Keep unresolved failures visible during a new capture. While a retry is underway, show that it is saving and withhold another retry. Permanent refusals keep their own explanation and explicit discard action. A local capture or storage failure uses the capture error, without a browser retention assurance. Reload/restart preserves acknowledged takes and their sentence and captured support context. Retrying a pending save does not duplicate it. Earlier takes are never overwritten by a new one.
- A saved take is accessible again from its card/history after reload and application restart. Keep this a simple replay control, not an audio analysis dashboard.
- The revealed card has one 48 px row of **Ref**, **Mine** and **Compare**. Mine and Compare remain disabled in their slots until a take exists. The full-width 64 px microphone is directly below, in the same place on both card sides; capture/request/playback state appears inside it. **Recording history** in **More actions** opens a listening screen for the displayed sentence. Group takes by the device’s local capture date, newest first, with the local time and known duration on each row. Tapping the active row stops it, and choosing another switches playback. **Back to practice** or Escape stops playback and restores the same card. Phrase details list every sentence with its own reference and inline history toggle. Both views page through older takes and show **No saved recordings yet.** when empty. Captured context stays in storage; today's facts distinguish saved takes from pending uploads, excluding active captures and refused takes.
- An outside pause, such as a headset media control, ends automatic comparison quietly and leaves both replays available. Navigation/cancellation stops media and releases its resources. Microphone failure offers retry or silent practice and creates no forgetting grade.

Learner recordings stay private and never enter AI preparation or speech providers. Store original bytes and emitted MIME without server-side transcoding or speech inspection. Retain existing upload bounds and pending browser storage where needed for the working recorder. Warn about the 8 MiB capture cutoff before the 12 MiB upload limit; this is a technical size limit, not a desired speaking duration. Preserve recoverable interrupted audio, but do not claim to recover an unflushed tail after abrupt browser termination.

## Browser constraints

These are observed device constraints worth retaining, not a reason to rewrite audio:

- **iPhone/touch:** native microphone defaults; acquire a fresh stream per take and release it after final recorder data, before comparison playback. Forcing processing off previously produced silent captures.
- **macOS Safari/desktop:** request processing off and keep input open across takes until leaving practice. Reopening per take switched Bluetooth profiles and interrupted playback; do not apply the touch-device rule to desktop.
- Use the emitted MIME, even when it appears only after recording starts. Keep playback cancellation bound to its initiating take/card so late events cannot play or save against another card.
- Prepare the audio element during the **Reveal**, **Ref** or **Compare** button gesture for browsers with per-element activation, because the reference may still have to be downloaded to [the device](decision-online-only.md#reference-audio-on-the-device). Give it the reference only after the server reveals the answer and the displayed view is still current.
- Feature-detect the optional [Audio Session API](https://www.w3.org/TR/audio-session/). Capture uses auto or play-and-record; playback-only while input is live can end tracks. Use playback for comparison after input release where appropriate. Browsers without a writable API use native behavior.

The [WebKit capture-interruption notes](https://webkit.org/blog/18194/release-notes-for-safari-technology-preview-251/) support caution about disabling echo cancellation; actual-device checks remain decisive for this app. Desktop input retention is released on leaving practice, not after every take.

## Acceptance boundary

Automated browser tests must be silent and cover final encoder data, ownership, retry and saved replay against the real backend. The learner has manually checked iPhone use, headset routing, recording and listening on their own setup. Recheck the affected path when a change or reported issue calls for it. Synthetic audio cannot establish how a device sounds or routes playback.

Playback comparison is a learner aid, not a validated automatic pronunciation assessment or proof of conversational transfer. Backups include every saved take under the [stopped-app procedure](architecture.md#backup-and-restore).
