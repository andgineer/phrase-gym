# Small personal application

## Application boundary

Phrase Gym is a lightweight Python server for the retained Vue frontend and HTTP API. SQLite and audio files live on the server. The learner opens Phrase Gym in a desktop browser or from the phone's Home Screen in standalone mode. Only Coach runs in the background on the learner's computer. The browser is the sole interface, with no desktop launcher or native Coach window.

Retain the original Vue visual and interaction design. The brand row with installed version, Practice / Library / Coach / Settings tab bar, warm page, centered practice card, serif phrase heading, prominent microphone control and responsive spacing are established interface choices. Every page keeps a visually hidden heading; the highlighted tab names it. The brand returns to Practice. A [language line](decision-personal-preferences.md#separate-learning-languages) of the learner's shown learning languages sits above the content of every tab except Settings, which manages the shown languages. Each learning language's pages have their own bookmarkable address, and an address that names no shown language opens the first shown one. Tabs and the language buttons replace the address without adding history entries. Leaving a card through any tab or language button finishes and retains capture, flushes uploads and closes only the client card, so Daily can resume the server view. Show only controls supported by the current Python API.

The home-screen client uses the existing dotted brand icon, a web manifest and Apple installation metadata. The shell and rating dock reserve the device safe areas; the scrolling card content clears both the header and dock. Text fields use at least 16 px, and the interface follows the system dark palette. The manifest opens Practice and offers a Coach shortcut where the browser supports shortcuts. The [availability rules](decision-online-only.md) also apply to the installed client.

The Python server must work on both macOS and Linux. Coach and its per-user background service must work on macOS, Linux and Windows. CI runs the Python tests and a real background-service check on Linux and Windows besides the full macOS gate. Playback and recording target browsers on macOS and the iPhone Home Screen app, the devices the learner practises on. Linux browser audio is not supported: the learner does not practise there, and every audio change would need checking on one more platform. Running the server on Linux does not require a Linux browser.

Phrase Gym owns phrases, practice, scheduling, settings, recordings, the durable preparation request state and publication of ready content. A separately runnable, headless Python Coach owns reference synthesis, preparation CLI calls and their heavier dependencies. Phrase Gym owns the only user interface. Server startup must not depend on Piper, a model runtime or a preparation CLI subprocess. Already prepared practice remains available while Coach is stopped.

Python is chosen for straightforward local iteration and the Coach's speech/model integration. Use ordinary libraries for Phrase Gym's HTTP validation and scheduling and for Coach's speech work rather than maintaining ports of their internals. Keep the Phrase Gym service small even when Coach has large dependencies.

## Package and commands

Ship one `phrase-gym` Python distribution from one `pyproject.toml` and `uv.lock`. Keep all Python application source under `src/phrase_gym/server/`, `src/phrase_gym/coach/`, `src/phrase_gym/contracts/` and `src/phrase_gym/deploy/`. `contracts/` holds the validated exchange shapes and the pure text rules they enforce that both the server and Coach use: languages, imported phrases and their sentence cards, Coach work and results, sentence gaps and search keys. It depends on neither side, so Coach validates exactly what the server accepts without loading the server; the server's own API shapes stay in the server. The server never imports Coach, and Coach never imports the server package, FastAPI or uvicorn; tests enforce both directions. Put server HTTP adapters under `server/api/`; keep command parsing and dispatch small in each side's `main.py`. Server flags, such as port, override configuration. Each module has one focused responsibility and follows the repository size boundary.

Core dependencies support the server alone. Coach provisions Piper, Qwen and Serbian StyleTTS2 in separate, pinned per-user environments under the [reference speech decision](decision-external-preparation-agent.md#reference-speech). The optional `coach` extra can supply later preparation dependencies, and the `deploy` extra is reserved for deployment tooling. The same wheel contains all four source areas, even in a lean installation. Keep the [installed package instructions](../docs/src/en/installation.md) independent of checkout tooling. Server startup and CLI help work with core dependencies alone. Server runtime code must remain independent of Coach and deployment tooling. The separate server and Coach processes use the same installed distribution.

The distribution installs two commands. `phrase-gym run` starts the server in the foreground for local use. `phrase-gym deploy` installs or upgrades the server on the [shared host](#shared-host-with-dinary) over SSH. It installs the distribution without extras, so the host gets only the server's dependencies and no speech runtime, provider login or Coach service.

`phrase-gym-coach` runs foreground preparation. `phrase-gym-coach install` registers and starts the per-user background Coach service. `phrase-gym-coach uninstall` removes that registration while preserving application data. The `deploy/` package owns Coach service registration and server deployment. Both must work without the `deploy` extra.

The service uses macOS per-user launchd, Linux systemd user services and, on Windows, a Task Scheduler task for the learner that starts at logon and needs no administrator rights. Task Scheduler neither restarts a program that exits nor captures its output, so on Windows the task runs a small windowless host that starts Coach without a console window, writes its log and restarts it; ending the task ends Coach and its CLI calls with it. The Windows service inherits the learner’s logon environment, with the terminal’s `PATH` and the workspace override on top. Other platforms run Coach in a terminal. It runs the `phrase-gym-coach` that registered it with the learner's install options and restarts Coach after a crash or kill. Learners register the installed package. A developer may register a source checkout, so the service runs the code checked out there; the install report and `--version` name the checkout so it is never mistaken for a release. Service managers start with a minimal environment, so the service carries the learner's `PATH` from install time to find the CLIs, and the Coach workspace override when one is set; it never carries secrets or the rest of the environment. It does not move Coach into the server process or bypass the API-only handoff.

The distribution includes the built Vue client and required application resources. Installed user commands need no source clone, Node or Invoke. Invoke remains the repository's development, build, test and release entry point and may wrap packaged user operations. Keep the current documented development and installation commands accurate until the corresponding packaged commands are implemented.

## Responsibilities

Keep HTTP adapters, content validation/import, practice policy and persistence focused in Phrase Gym. Keep synthesis and bounded AI execution in Coach. Vue renders state and owns browser audio effects. A pure practice reducer and focused route, preferences and audio adapters keep orchestration out of the main view. The current-view completion workflow owns the atomic phrase/FSRS and `practice_log` write; selection, publication and library reads remain separate responsibilities. HTTP adapters do not open hidden writes. Generate client API types from Phrase Gym's Python contract. There is no need to preserve every prototype endpoint or module boundary.

All preparation submissions, whether an external agent's package or text sent from the Coach page, enter through the Phrase Gym API. The browser submits and reads [Coach results](decision-external-preparation-agent.md#results-in-coach) through that API without polling or contacting Coach directly. Practice receives service-failure notices with its existing practice facts. Complete external-agent submissions include all reference audio and are validated and published atomically for immediate practice. The selected lesson ID and text-only preparation request are persisted in SQLite before acknowledgement, even when Coach is offline. New destinations are created in the same transaction. Publication resolves that ID in its own transaction. Lesson membership is independent of source item identity. Coach retrieves pending work and submits results only through that API; it never reads or writes the application database directly. Coach does not poll: it holds one open claim, which the service answers as soon as text is submitted or retried, or empty after a day so a silently broken connection is replaced. A lost connection is retried every two seconds. Coach prints each claim, publication, failure and connection change to its standard output, and the server prints its data folder at start. Phrase Gym validates results and publishes the entire ready batch, including references, in one transaction. Stable request/result IDs make retries idempotent across restarts and lost responses. Coach can claim interrupted work again. Phrase Gym distinguishes terminal language decisions from retryable service failures. Unrelated ready practice continues meanwhile. Use the smallest database-backed handoff that provides these guarantees; no broker, general distributed worker framework or high-availability protocol is required.

Use one application database and data directory outside the model's workspace. Keep unfinished work, original reference audio and learner takes with their item and sentence associations and recorded puzzle snapshots. Ordinary SQLite transactions make batch publication and a rated phrase/`practice_log` update coherent. Retrying a completed submission or grade must not duplicate phrases or practice completions. Phrase Gym remains the database writer; do not construct a general event platform.

Record the prompt, answer and support with each saved take so later edits cannot misdescribe playback. A replacement meaning starts a new phrase. Simple take snapshots suffice; immutable profile registries, publication generations, cross-target dependency graphs and versioned job capabilities are not required.

### Requests from the browser

**The main goal of the client is as few server calls as possible.**

- A request is made only when something the learner does needs it: starting or finishing a practice step, saving a recording, sending text to Coach, changing or deleting something, opening content this device does not hold yet, or pressing **Sync**.
- Reference data (languages, settings, lesson and phrase lists, the version and similar lists) is fetched as rarely as possible. The device keeps it, whatever its age, until something the learner did or a [change made elsewhere](decision-online-only.md#changes-made-elsewhere) outdates it.
- There is no polling. Returning to the app, moving between tabs or languages and the passing of time cause no request without a named need. The [stored-read rules](decision-online-only.md#stored-reads-and-sync) name every such need; a new one is added there first.
- The client never checks for a newer version of itself and never reloads itself. The installed app updates on the platform's own schedule. Client files whose names carry a content hash are kept permanently, so they are downloaded once. The page itself is compared by content alone: after a rollback the older page replaces a newer copy, whatever the file dates say.

### Coach request lifetime

Give each deliberate **Send** a fresh request ID independent of the text, capturing the current language choices and destination. Only an explicit repeat of a send whose answer was lost reuses its ID and frozen material; the page offers it as **Retry sending** beside the error and keeps the draft. A repeat is acknowledged from the waiting work or the live evidence of its finished request, with the destination it originally created or chose, even when an identical card in another lesson completed it. A repeat with nothing left is refused and queues nothing. Different material under a used ID conflicts, before or after the request finished. A late result, failure or dismissal for one request cannot affect another, even for identical input.

Keep a typed Coach request only while work is pending, in progress or awaiting resolution of a service failure. In one write transaction, compare the [finished item](decision-external-preparation-agent.md#results-in-coach) with the live Library, publish it with all its references if distinct, and delete the request. An exact match completes successfully without writing another card or audio file. A terminal rejection also deletes the request when saving the notice. A rollback leaves the request recoverable.

The live card or temporary inbox notice keeps the request's original destination, a fingerprint of its submitted material and its accepted result identity. Use them to acknowledge an identical result retry after a lost response. Requests finished before the fingerprint was kept have none, so a repeat of one conflicts rather than guessing its material. Reject conflicting or obsolete results without changing the Library or reviving work. Keep no archive of completed requests. Preserve external package identities, status and retry guarantees independently.

## Database access

SQL is hand-written against SQLite, without an ORM, query builder or added dependency. Each workflow's transaction takes SQLite's write lock up front, and the queries rely on SQLite's own date comparison, JSON functions, replace-on-insert and backup copy. The application is fixed to SQLite, so database portability buys nothing.

Rows that are read whole or passed between functions are typed records whose fields equal the query's columns. A query returning a column the record lacks, or lacking one it has, fails instead of silently dropping data, and the type checker rejects a misspelled column before commit. A test compares each whole-table record with a freshly created database, so a new upgrade step that changes one of those tables fails the tests until its record matches. Records keep stored values in their stored form: JSON stays text and flags stay integers until the code that uses them decodes them. A read that names a few columns and uses them beside its own SQL text stays a plain row.

A SQLAlchemy 2.1 proof of concept against this codebase (November 2026) found no reason to adopt an ORM:

- The SQL surface is small: 89 SQL calls in 3,160 lines of server code over 13 tables, four upgrade steps and a 61-line upgrade runner, with five runtime dependencies. SQL text is assembled only from fixed fragments (the search, lesson and date filters, the shared schedule column list and the phrase and sentence inserts), and every value is passed as a parameter.
- The actual weakness was 155 column names read as strings, which the type checker cannot see; it flags the same typo on an ORM class. Tests against a real SQLite file caught such typos. Typed records close this gap for rows read whole or passed between functions, without a dependency.
- By default the ORM lost updates: two writers read the same phrase and the second save silently overwrote the first. Restoring the up-front write lock took about ten lines of connection hooks, and a first attempt left the database locked.
- The ported rating save issued four statements where the current code issues two. The ported search took 24 lines against about 15, and table declarations took 59 lines for 3 of the 13 tables while duplicating the schema upgrade steps.
- It added about 10 MB installed (1.3 MB more if its migration tool replaced the upgrade runner) and about 0.1 s at start-up (93–124 ms warm import against 2–3 ms).

## Deletion cleanup

Phrase deletion removes visible records and invalidates the phrase’s active view in one SQLite transaction. When another phrase of that session waits for its recall, the transaction also draws the session’s next card, so the waiting phrase is not dropped whatever changed in the lesson filter or limits. Otherwise no card stays open and the next Start follows the lesson chosen then. Lesson deletion checks the confirmed membership and applies the same operation to every member in the lesson’s transaction. Deletion preserves completed practice snapshots and clears a deleted lesson from the active traversal filter. That same transaction durably records the owned reference/take paths awaiting deletion before their records disappear. Filesystem removal follows the commit; SQLite and filesystem changes are not claimed to be atomic. Paths remain pending until removal succeeds, with an already absent file treated as success.

Retry pending cleanup on server startup and through an explicit retry when cleanup fails. Expose the outstanding cleanup and actionable error until it succeeds, including after restart; do not report complete file removal early or restore a deleted phrase. The browser learns the cleanup state from the answer to its own deletion, and asks for it at start only while a cleanup it knows of is unfinished. Retry only recorded owned paths, and never reuse those paths for a replacement phrase or take. A small pending-path record suffices; no general job framework is needed. Late uploads still fail for the deleted phrase and cannot publish an orphan recording.

## Growth after the MVP

Preserve stable phrase/source and take identities, recorded support and independent audio references. Keep scheduling policy separate from activity presentation and recording storage. [Extra practice](decision-transfer-and-engagement.md) uses the same phrase and current-session rules as Daily; it does not need a second phrase identity or general activity engine. Each [learning item](decision-targeted-drilling.md#learning-objectives) owns one schedule and its sentence cards. Each sentence owns its reference and has a stable identity independent of the active puzzle. The phrase loop uses one completed-practice log and one mutable current-view record per learning language, with no separate historical attempt or review tables or duplicate daily aggregate counters. Two date-keyed values per learning language store Extra allowance targets; live settings and indexed log counts determine remaining capacity.

Avoid placeholder dialogue tables, generic workflow engines, plugin frameworks and speculative API endpoints. Follow the [data compatibility rule](#releases-and-data-compatibility). Import packages use the current format only; older package formats are rejected rather than converted.

## Local access and privacy

In the current local setup, Phrase Gym and Coach run on the same machine. Listen on loopback and serve Vue and the API from the same origin. Retain basic Host/Origin checks against unrelated websites. There are no accounts, application credentials, synchronization or public endpoints in the MVP. The learner has authorized private iPhone access through Tailscale Serve. Keep the backend on loopback and opt in to one exact HTTPS machine origin; Tailscale controls which tailnet devices may reach the shared library. Do not use Funnel or a public listener. This adds private access, not per-user data separation or automatic iPhone audio qualification.

External course extraction happens outside the app. Imported source links are attribution, never instructions to fetch or execute anything. Model preparation payloads contain only submitted material and relevant language choices, never learner recordings, application-store contents, secrets or repository .env files. Coach uses its approved local login for CLI work but accesses Phrase Gym data only through the API. Published practice works while Coach is offline as long as Phrase Gym is running.

## Shared host with dinary

Deploy only the Phrase Gym server to the Oracle Cloud VM that runs dinary. It hosts the Vue client and API and stores the database, finished reference audio and learner recordings. Give Phrase Gym its own service, loopback port and data directory, and leave dinary's route, service and data alone.

Both free-tier VMs have 1 GB of memory and 2 CPUs, so spare memory decides. Measured on 2026-12-23:

| | VM with dinary | VM with echo-words and the dinary replica |
|---|---|---|
| Memory available | 562 MB of 956 | 251 MB of 956 |
| Neighbour's memory | 113 MB | 437 MB, allowed up to 700 MB and never swapped |
| Disk free | 34 GB | 38 GB |
| Default HTTPS port | taken by dinary | taken by echo-words |

The server used 58 MB at rest and peaked at 272 MB with four 15 MB uploads at once. Next to echo-words, that peak and a loaded Piper voice could exhaust the machine. The service is capped at 300 MB so that it is restarted before it can starve dinary. Dinary holds financial data under the same system user, so the service sees no home folder except its own. The replica VM remains dinary's recovery target. Phrase Gym's library is not part of dinary's replication and needs its [own backups](#backup-and-restore).

Use Tailscale Serve for HTTPS and tailnet policy for access control. Phrase Gym takes its own HTTPS port, 8443 by default, so each app has its own browser origin. Sharing dinary's origin would let its service worker answer Phrase Gym's pages. Keep the backend on loopback. The server accepts only the exact private address including its port. The browser and laptop Coach use that address without separate application logins or API keys.

Coach prepares cards and synthesizes speech on the learner's laptop. The laptop service initiates all communication with Phrase Gym through the API. Its long-held claim uses TCP keepalive, because a laptop that slept would otherwise wait on a connection the server has already dropped.

### Deployment

The deploy command runs from the installed package and needs only SSH access, passwordless sudo and a connected Tailscale on the server. It adapts dinary's deployment code. An installed package deploys the published release with its own version, so upgrading means upgrading the package and deploying again. An editable install never guesses what to deploy: the operator always names a release tag or commit, and that version is built from the checkout in a separate copy, so unfinished edits neither block nor reach the server. This puts a fix, even an unpushed commit, on the server without CI or PyPI, and the version shown there names the commit. A package file can be sent instead. Coach needs the same version as the server. Release and server deployment code stays compatible with Python 3.10 because other repositories reuse it; the application itself needs only its pinned Python. It does not provision or harden the host.

A deployment refuses an HTTPS port used by another app or open to the public before it changes anything. The new release is installed beside the running one, and the database is copied to the learner's computer before the service restarts. Publish the private address only after the new version answers. Ordinary upgrades can then remove the previous release. A failed start is reported with the service log and is not rolled back automatically, because the database may already be upgraded. The service definition on the server says which installation is live, so upgrades and backups always follow it. A release that cannot open the live library is refused before anything changes.

The first deployment can take the learner's library along. It sends a snapshot of the database and the audio files that the library refers to. Stored audio paths are absolute, so the snapshot is rewritten for the server's data folder. The learner's own folder is never changed and remains the fallback. Before the library goes live, the server compares every received file with what was sent and opens the library with the new release. A normal deployment refuses to overwrite an existing library.

A [fresh bank](#releases-and-data-compatibility) or a [restored backup](#backup-and-restore) can replace a live library. It is installed beside the current installation in a dated folder with its own release and data, because the previous installation must stay complete and unchanged for rollback, even when both carry the same version number. The switch keeps the private address. The running service is not touched until the new bank has passed its check and the current database is on the learner's computer, except that a [restore](#backup-and-restore) does without that copy when the database is damaged. The server cannot see takes still waiting in a browser, so the operator must confirm that uploads have finished.

If the new installation does not become healthy or the private address stops answering, the previous release, data folder, service definition and nightly backup come back automatically. If the previous installation did not work before the switch either, the report says so. After a successful switch the operator can return to them with one command. Repeating a return that was interrupted, or whose outcome never reached the operator, finishes that same return, so it cannot reach an even older bank by accident. Neither direction moves practice between the banks, and the bank left behind stays on the server. Never merge the two histories.

## Coach provider selection

The **Coach provider** setting defaults to **Autodetect**. Coach tries the learner’s available access routes in the following order. Gemini free is the only Gemini route. A Gemini subscription is not supported: two subscription routes already prepare full cards and Gemini free covers their outages, so a third would add a [preparation flow](decision-external-preparation-agent.md#preparation-by-provider) to measure and maintain with no gain the learner is known to need.

| Setting | Routes, in order |
|---|---|
| Autodetect | OpenAI subscription (Codex), Anthropic subscription (Claude Code), Gemini free |
| A pinned subscription | The selected subscription, then Gemini free |
| Gemini free | Gemini free only |

A pin persists across submissions and fallback never changes it. Explicit CLI flags override Settings for the Coach process. Existing `--cli codex` and `--cli claude` pin their respective subscriptions. `--cli gemini` pins the existing free Antigravity route.

Use the learner’s normal subscription login, never an API key, without changing global settings or prompting for login. Each CLI gets a copy of the learner’s environment without any vendor’s API keys or billing switches, such as Codex’s API-key login or Claude Code’s Bedrock, Vertex and Foundry switches, and without the session variables of a Claude Code that started Coach, so Coach behaves as if run from the learner’s own terminal. Claude Code’s subscription token from `claude setup-token` is a login, not an API key, so it is kept. Subscription routes use included quota only. Skip an unavailable subscription or a call that would use paid overage or a billable API instead. A successful free Antigravity call is evidence for the free route alone. No paid API fallback is allowed.

Check subscriptions lazily in routing order. Prefer the signed-in CLI’s reliable access status. When that is inconclusive, use one short, bounded **Reply OK** request on a known subscription-only model, with its exact ID and supported effort. The probe must use the subscription login with no API key, paid API path or model substitution. Success establishes working access to that model without identifying the learner’s exact plan. A model also available for free cannot distinguish the tiers. Treat a denial, timeout or quota error as unavailable for now. Cache the result briefly per provider in the session and invalidate it after an account or configuration change or an actual access failure. Avoid probing for every card.

**Gemini free uses news-recap’s working Antigravity CLI path.** Reuse its existing login, file-based prompt, JSON response/error/usage handling, one active launch and ten-second launch spacing, with AI-credit overage switched off for each call. Start with `gemini-4-hydrogen-low`, whose ID specifies the effort. Antigravity retires and renames its models without notice, so only when `agy` rejects the configured model does Coach look for a replacement, following news-recap’s rule: read the signed-in account’s tier and entitled models through `agy acp` without sending a prompt, require the free tier, keep the configured effort, and prefer the configured family, then the CLI’s current family, then other listed Gemini models in the CLI’s order. Live entitlements decide eligibility, never family names, version numbers or API prices, so a future free family needs no Coach release. Try at most three replacements, each once, advancing only on another model rejection. Use a replacement that completes a call for the rest of the run and save it in the Coach workspace, so later runs start on it while the package still configures the rejected model; a rejected saved choice is rediscovered. A paid or unknown tier, missing metadata or no free Gemini at that effort keeps the original error. Authentication, quota and capacity errors follow the existing runner’s error handling and never trigger a switch. On the English and German held-out inputs `gemini-4-hydrogen-low` gave the same accept, reject, target and correction decisions as the retired Flash model at about 13.3k tokens per call. See news-recap’s [agent integration guide](../../news-recap/spec/agents.md), [runner](../../news-recap/src/news_recap/recap/agents/ai_agent.py) and [discovery](../../news-recap/src/news_recap/recap/agents/antigravity.py).

Advance only when the service cannot complete the required work, for example because the CLI, authenticated tier or required model is unavailable, a quota or capacity limit is reached, or a call times out. A content rejection or unresolved language judgment ends the submission under the [input decision](decision-external-preparation-agent.md#input-decisions). Use a bounded ordered pass per preparation attempt. Track attempted routes on the same submission across interruptions, skip duplicates, and stop at the first complete result. If a required verifier fails mid-attempt, discard the incomplete draft. The next eligible route must complete the qualified flow under the same request ID. Publish at most once. If all eligible routes fail, retain the reasons and show a service failure in the Coach inbox with an explicit retry.

Every tier follows the same language and publication rules. Free access may supply fewer examples or a verified basic exercise. It must complete the checks required for that exercise, including the independent verifier on a route selected for enrichment. Limited quota cannot justify publishing a partial or unchecked card.

Every model call, including development review and retry, specifies an exact available model ID and supported effort. Record the requested and actual route, tier, model, effort and reason for any switch without account identifiers or secrets. Keep a small adapter interface, bounded execution, JSON results and output caps. Subscription CLI calls carry the prompt directly in the command, so the model does not spend extra rounds fetching its task; where the platform's command-line length limit would be exceeded, they fall back to a prompt file. Standard input is never used for prompts because both subscription CLIs fail with it. Gemini free keeps news-recap’s file-based prompt. Reuse news-recap’s runner behavior without building a shared package. Apart from the login, choose the cheapest CLI setup that keeps card quality: cards need no tools beyond reading a prompt file, so Claude gets only its file-reading tool, limited to the call's folder, with no MCP servers and only user settings, and Codex skips project instructions and its plugin, app and other unused tool descriptions. On the 12 held-out English inputs this setup used 644,181 tokens on Claude and 417,958 on Codex for the same ten cards and two rejections, about 54k and 35k per request. Coach runs from the installed package and never needs a source checkout. Keep [attempt storage](development.md#running-coach-from-source) separate from speech assets and from the fresh temporary folder used for each call and its prompt file, so no repository instructions load. The repository's ignored `.phrase-gym-coach/` holds only developer measurement and harness files.

## Backup and restore

The [learner backup procedure](../docs/src/en/backup-and-restore.md) requires completed browser
uploads and a stopped server and Coach. The backup must capture the entire server data
directory. A database copy alone cannot preserve reference audio or saved takes, and a
live SQLite file may depend on its journal. Pending browser recordings are outside the
server snapshot. Treat backups as private learner data.

A restore must preserve the original until the replacement has been verified with a
compatible application version. Keep the [pre-upgrade database copy](#releases-and-data-compatibility)
distinct from a full backup.

The deployed server backs itself up every night without stopping to the learner's Yandex
Disk, separate from the cloud provider that hosts the server. It uploads new audio and then
a checked database snapshot, so every snapshot on the disk has all its audio beside it.
Seven daily, four weekly, twelve monthly and all yearly snapshots are kept, as for dinary.
Audio is never removed from the backup, which keeps older snapshots complete and also keeps
recordings the learner deleted.

Each bank has its own backup folder. Thinning a shared folder would delete the snapshots of the
previous bank, which its rollback may still need. A [switch](#deployment) or a restore therefore
starts a new folder named after the new installation, and a rollback returns to the old one. The
backup command refuses the folder of any other bank on the server, and any folder that already
holds snapshots this installation is not known to have written, because a replaced server leaves no
trace of its bank. The deploy, backup and restore commands record the folder in use on the
learner's computer in `backup-destination`, a one-line text file in the per-user
`phrase-gym-deploy` data folder (`~/Library/Application Support/phrase-gym-deploy` on macOS), which
the morning copy and the restore read. A restore that cannot set up a new nightly backup keeps the
record, or notes the restored folder if there was none, because it may be the only trace of where
that backup is.

The last snapshot on the disk tells which audio is already there. The disk is not asked,
because Yandex limits requests: checking 2,762 files took five minutes on 2026-12-23. Yandex
is trusted to keep what it stored. Whole archives are not uploaded either, because uploads
from Oracle Cloud to Yandex are slow and get interrupted: 294 MB did not get through in 35
minutes.

A packaged command checks a data folder, the current library by default: the database and
every audio file it refers to, recordings against their stored checksums. Each morning the
learner's computer copies the backup from Yandex Disk, runs this check on it and packs the
database and audio into one archive. It reports a broken or outdated backup by email.

A backup counts only if it can be restored, so one command brings a nightly backup or a morning
archive back to a server. It runs on the learner's computer rather than from a button in the app,
because the app is unavailable when its server or library is lost. It reads the cloud disk from
that computer too, because a lost server takes its own cloud access with it. The source is only
read, and only the chosen snapshot and the audio it refers to are downloaded: the folder also
keeps the audio of deleted recordings.

The backup is unpacked and checked on the learner's computer before the server changes. A damaged
or incomplete one is refused, and the message names the next older one to try. A backup that
needs a newer release is refused as such, not as damaged. Entries of an archive are untrusted:
only the database and the audio it refers to are taken out. Files of deleted phrases that still
waited for removal are never restored, so the restored library has nothing left to clean up, while
audio still in use is kept. Moving a learner's own folder refuses that state instead, because
there the files still exist and the running app can finish the job.

An empty server gets a first [deployment](#deployment). If the library does not start, the server is
emptied again, so the restore can simply be repeated. Once it has started it stays, even when opening
its private address is reported as failed, because practice may already have begun there. A server with a library keeps it: the restored one is
installed beside it with the same automatic return and rollback as any switch. Practice since the
backup will be missing, so one explicit option confirms the replacement and the finished uploads
together. Unlike other switches, a restore continues when the live database cannot be
copied to the learner's computer, because a damaged library is the usual reason to restore. It
says so, and the damaged files stay on the server.

A restore also succeeds without a nightly backup when the server cannot reach the cloud disk, as a
new server usually cannot, and says how to set one up. The nightly job of the replaced library
stops either way: it would go on thinning the very snapshots that were restored.

## Releases and data compatibility

Reuse useful Python code from Git and useful behavior/tests from both prototypes. Retain the Vue audio implementation and its real-device findings. Do not translate the Rust backend feature for feature or maintain two shipping backends. Change Vue and the new API together where that makes the reduced product simpler.

**Fresh bank for progressive practice.** Create a separate data directory and schema
baseline. The previous bank, import format, review history and FSRS state need no
conversion or compatibility path. The old ratings cannot establish successful recall.
Refuse to initialize over an existing incompatible library. The bank has its own default
data directory and its own browser storage for pending takes, so both versions can stay
installed side by side. Preserve the original
database, references, recordings and pending browser takes. Never attach an old upload
to a new sentence. Keep a complete [backup](#backup-and-restore) for use with the
matching previous version. Starting fresh grants no permission to erase or deploy.

For later changes within a released bank, preserve its data in place. Upgrades are numbered SQL steps shipped with the server and applied automatically at startup, before anything is served: the server first copies the database to a dated backup file beside it, then applies every missing step and records the new version in one transaction, so a failed step leaves the database at its old version. A new database is built from the same steps, giving the schema one definition. A step never changes once a learner database may have applied it; a correction is a new step. Upgrade only within the same bank format. Phrase Gym uses plain SQL with no object models, so a migration library's model comparison and downgrade scripts add dependencies without benefit; the automatic backup provides the way back. Unknown, older or newer schemas fail with an actionable message and leave the data unchanged. Settings are one JSON document in the database rather than a column per setting, so adding or retiring a setting needs no upgrade step: a missing setting reads as its default, an unknown stored one is ignored, and the next save rewrites the document. Rollback uses the previous application version and its complete backup; it needs no concurrent operation support.
