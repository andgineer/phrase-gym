# Application availability

The browser needs a connection to Phrase Gym for library, practice, imports, settings and saved takes. In the current local setup, the learner can practise prepared material without internet access. After [deployment to the shared host](architecture.md#shared-host-with-dinary), the browser will need private network access to that server. Practice will still work with the laptop off. Text submitted for preparation will wait for Coach to reconnect.

If the application stops, show a clear connection message and Retry. Keep active media stoppable, preserve already captured pending takes and avoid confirming unsaved work. On reconnection, resend the same pending writes and reload the confirmed card/session state. Retrying must not duplicate a review or recording.

Home-screen installation opens the same server-backed client in standalone mode. It adds no service worker and no offline practice.

## Stored reads and Sync

Stored reads serve the goal of [as few server calls as possible](architecture.md#requests-from-the-browser). The browser keeps what it reads from the service (practice counts, facts, lesson and phrase lists, Coach results, settings and the version) in local storage for up to 24 hours, as dinary does. Opening a page, switching tabs or languages, switching back to the window or reloading reuses a stored read and makes no request. Writes, practice actions and anything that changes server data always go to the service.

A stored read is replaced on its next use when:

- this browser made a write that can change it (a rating, a deletion, a Coach submission, a settings change), including in another tab;
- its own time bound passed: a new learning day, or the moment a studied phrase falls due, because counts change then without any write;
- Coach still has unfinished work, because Coach publishes cards on its own; while any submitted text is waiting or being prepared, Practice, Coach and phrase-list reads are not reused;
- 24 hours passed, which bounds changes made elsewhere: another device, an external-agent import or direct API use;
- the learner pressed **Sync** in the brand row, which drops every stored read and re-reads the open page;
- a new client build is loaded, because its reads may have another shape.

Returning to view also closes a practice card [left open since an earlier learning day](decision-core-trainer.md#current-views-and-retries).

A settings save sends only what the learner changed since the last settings the service confirmed, because another device may have changed the rest. The service combines it with its current settings, refuses an invalid result and answers with the whole. That answer updates this device, except where the learner has already changed something again; that newer change is sent next. A failed save keeps the edit and sends it with the next change, without repeating on its own.

Starting Daily or Extra always asks the service, so a stale count can never advance practice past the server's real state. Lesson and phrase lists follow the same rules, so each language's lists are loaded once, and a chosen lesson's phrases once more. They show nothing that changes with time alone, so a new learning day does not reload them. A typed search always asks the service, because keeping every search would fill the device.

## Reference audio on the device

The first time a sentence is played, its reference audio is downloaded whole, in one request, and kept in the browser's storage. Every later play of that sentence, in any card, comparison or phrase details, uses this copy, also after the app was closed or **Sync** was pressed.

- A sentence's audio never changes after publication. New audio is always published under a new sentence identity, so a copy cannot become outdated.
- The device keeps several hundred sentences and drops the oldest downloads first. When storage is full, unavailable or cleared by the browser, playback still works and only costs another download.
- Deleting a phrase or lesson also removes its audio from the browser where it was deleted.
- Saved takes played from history are not kept, because neither their number nor their size is bounded.

Retain the useful Vue pending-save behavior; it protects ordinary reloads and brief outages. Do not create an offline scheduling engine, service worker, synchronization service or availability framework. The browser must not advance through unconfirmed scheduled reviews while the application is unavailable.

Coach can be offline when the learner submits preparation work. Phrase Gym acknowledges the saved request. Coach processes it after returning online. A failed or interrupted preparation affects its submitted batch, not ready cards. The browser does not contact Coach directly or require its availability to submit work. Retain interrupted work and make transport retries safe against duplicate publication. [Coach results](decision-external-preparation-agent.md#results-in-coach) distinguish rejected input from service failures.
