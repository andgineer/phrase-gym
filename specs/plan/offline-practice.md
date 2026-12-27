# Practise offline from a session stored in the browser

Builds on [fewer server calls](reduce-server-calls.md). Not started: the open questions come first.

**Goal:** with a downloaded session, open the app, practise, record and grade without a connection. Everything reaches the server later, once.

1. **Session package.** One request returns today's cards for a language: every step, sentence, hint, answer and the return days shown on the rating buttons. Audio comes with it: about 140 KB per sentence, so roughly 5–10 MB for 20 due and 5 new expressions.
2. **Browser database.** Store the package, audio and your position in IndexedDB, next to the recordings already kept there until they upload.
3. **Practice from the device.** The browser follows the downloaded steps and never calculates schedules. The server remains the only scheduler.
4. **Action log.** Each step, grade and recording is saved on the device first, with its own ID and real time. Later they are sent in order, in one batch; a repeated send changes nothing.
5. **Conflicts.** If another device already graded the expression that day, the server keeps both attempts in the history but reschedules only once, as it does today.
6. **Opening without a connection.** This needs a service worker that stores the app's own files. Its update check can be limited to about once a day.
7. **Safety.** Unsent grades and recordings are never deleted to free space or by an app update.
8. **Online too.** The same package serves normal practice, so a whole session could need one download and one upload.
9. **Spec change.** The [current decision](../decision-online-only.md) forbids an offline cache and a service worker. Replace it before any code.

**For the brainstorm (not decided):**
- When to download: on Start, on opening the app, after finishing a session, or by a button?
- How much: today only, or several days ahead? All languages or the current one?
- When to send: after each card when online, at the end of the session, or on reconnection?
- What happens to a session downloaded yesterday and practised after midnight?
- Are Extra and Practice from the Library available offline?

**First step after the brainstorm:** a small trial on your iPhone Home Screen: open offline, play stored audio, record, close, reopen, send.
