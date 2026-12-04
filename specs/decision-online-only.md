# Local application availability

In the current local deployment, the browser needs the running Phrase Gym service for library, practice, imports, settings and saved takes. It does not need an internet connection or a running Coach to practise already prepared material. A provider connection is needed only when Coach performs preparation that calls that provider; first-MVP phrase text is externally prepared and reference speech is synthesized locally by Coach. Later cloud placement would require its own access and connectivity design.

If the application stops, show a clear connection message and Retry. Keep active media stoppable, preserve already captured pending takes and avoid confirming unsaved work. On reconnection, resend the same pending writes and reload the confirmed card/session state. Retrying must not duplicate a review or recording.

Home-screen installation opens the same server-backed client in standalone mode. It adds no service worker or offline cache.

## Stored reads and Sync

The browser keeps what it reads from the service (practice counts, facts, lessons, Coach results, settings and the version) in local storage for up to 24 hours, as dinary does. Opening a page, switching back to the window or reloading reuses a stored read and makes no request. Writes, practice actions and anything that changes server data always go to the service.

A stored read is replaced on its next use when:

- this browser made a write that can change it (a rating, a deletion, a Coach submission, a settings change), including in another tab;
- its own time bound passed: a new learning day, or the moment a studied phrase falls due, because counts change then without any write;
- Coach still has unfinished work, because Coach publishes cards on its own; while any submitted text is waiting or being prepared, Practice and Coach reads are not reused;
- 24 hours passed, which bounds changes made elsewhere: another device, an external-agent import or direct API use;
- the learner pressed **Sync** in the brand row, which drops every stored read and re-reads the open page;
- a new client build is loaded, because its reads may have another shape.

Starting Daily or Extra always asks the service, so a stale count can never advance practice past the server's real state. Lists in Library and today's studied phrases stay in memory only and follow the same rules on page return.

Retain the useful Vue pending-save behavior; it protects ordinary reloads and brief outages. Do not create an offline scheduling engine, service worker, synchronization service or availability framework. The browser must not advance through unconfirmed scheduled reviews while the application is unavailable.

Coach can be offline when the learner submits preparation work. Phrase Gym acknowledges the saved request. Coach processes it after returning online. A failed or interrupted preparation affects its submitted batch, not ready cards. The browser does not contact Coach directly or require its availability to submit work. Retain interrupted work and make transport retries safe against duplicate publication. [Coach results](decision-external-preparation-agent.md#results-in-coach) distinguish rejected input from service failures.
