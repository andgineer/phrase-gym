# Installation and launch

Use Python 3.13 and [uv](https://docs.astral.sh/uv/getting-started/installation/).
Published packages include the built browser client:

```bash
uv tool install phrase-gym --upgrade --python 3.13
```

Until a release is published, install from a source checkout with Node 22.12+ on an LTS release:

```bash
uv sync --frozen
npm --prefix frontend ci
npm --prefix frontend run build
```

Start the server with:

```bash
phrase-gym run
```

For a source checkout, use `uv run phrase-gym run` instead. Open <http://127.0.0.1:8000>.
The server prints the data folder that holds its database when it starts. Use
`phrase-gym run --help` for the port and data-directory options. Keep learner recordings
outside the source checkout. Actual microphone and headset acceptance requires attended testing on
the learner's MacBook.

## Preparation with Coach

Coach is the application's separate preparation process for text typed into the **Coach** field.
It needs two things on the same Mac:

- At least one logged-in preparation CLI: the [Codex CLI](https://developers.openai.com/codex/cli)
  with your ChatGPT subscription (`codex login`), the
  [Claude Code CLI](https://docs.anthropic.com/en/docs/claude-code) with your Claude subscription
  (run `claude` and log in), or the free tier of the [Antigravity CLI](https://antigravity.google/)
  (`agy`, logged in once with a Google account). Coach uses your normal login and never an API
  key or paid API access.
- Internet access for the first use of a new voice. Coach installs the speech runtime and voice
  automatically. Choose Qwen or Piper for English in **Settings** → **Coach**. Other languages
  automatically prefer Qwen where supported, with Serbian StyleTTS2 on supported Macs and
  Piper elsewhere. See [Coach’s voices](piper-voice.md) for requirements and download sizes.

Coach is its own command, `phrase-gym-coach`, from the same package. Install the package with the
`coach` extra, which carries anything Coach needs beyond the server:

```bash
uv tool install 'phrase-gym[coach]' --upgrade --python 3.13
```

`pipx install --python python3.13 'phrase-gym[coach]'` works the same way. Run Coach in another
terminal while the server is running:

```bash
phrase-gym-coach
```

For a source checkout, use `uv run phrase-gym-coach`. `--url` points Coach at a server on another
local port, for example `phrase-gym-coach --url http://127.0.0.1:8001`, and `--once` prepares at
most one waiting text and exits. Coach receives typed text through Phrase
Gym's API, prepares a card, generates its reference audio and publishes it. Coach keeps one
connection open to the server and starts as soon as you send text; it prints each text it starts,
publishes or fails, and any lost connection. A card usually takes a few minutes. First-use downloads take longer and Coach prints their progress. Imports from
an external AI agent arrive with complete audio and do not need Coach.

The web page keeps what it has read for up to a day and asks the server again only after a change
made in this browser, a new learning day, or while Coach is still working. After an external-agent
import or practice on another device, press **Sync** next to the version to see the change at
once.

### Coach in the background

Instead of keeping a terminal open, register Coach as a background service of your user account:

```bash
phrase-gym-coach install
```

Coach starts at once, starts again when you log in after a restart, and starts again after a crash
or if Coach is killed, within about ten seconds on macOS and five on Linux and Windows. On macOS it is a launchd
agent of your login session, and macOS may show a "Background Items Added" notification; keep it
allowed under **Login Items & Extensions** in System Settings. On Linux it is a systemd user
service; `systemctl --user stop phrase-gym-coach` keeps it stopped until your next login, or until
the next boot when lingering is on. On Windows it is a Task Scheduler task named **Phrase Gym
Coach** for your account, registered without administrator rights; it runs Coach without a
console window, and its settings stay in `coach-service.xml` and `coach-service.json` beside the
service's `logs` folder. `install` passes `--url` and `--cli` to the service, for
example `phrase-gym-coach install --url http://127.0.0.1:8001`. Running `install` again replaces
the earlier registration, so use it to change these options.

`install` prints the service file, the `phrase-gym-coach` it runs and the log file. From a source
checkout, such as `uv run phrase-gym-coach install` in the repository, the service runs that
checkout's `phrase-gym-coach` and the code checked out there, and `install` says so; restart the
service after changing that code. `phrase-gym-coach --version` and `phrase-gym --version` show
the version and whether the command runs from a source checkout. The service writes Coach's output to
`logs/coach-service.log` inside Coach's per-user data folder, the folder that holds
[Coach’s voice file](piper-voice.md#piper-setup), or inside the folder named by
`PHRASE_GYM_COACH_WORKSPACE` when that was set during `install`. The service keeps only the `PATH`
of the terminal where you ran `install`, so it finds `codex`, `claude` and `agy` the way that
terminal did, and no other environment variables; on Windows the service also sees your logon
environment, as any program started at logon does. After installing or moving a CLI,
run `install` again.

On Linux, systemd starts user services when you log in. To keep Coach running without a login
session, run `loginctl enable-linger` once.

`phrase-gym-coach uninstall` stops the service and removes its registration. Coach's voices,
attempts and logs and Phrase Gym's data stay in place. When nothing is installed, it says so and
changes nothing.

### Coach provider

Choose which access Coach uses under **Settings** → **Coach** → **Coach provider**:

- **Autodetect**, the default, tries your Codex subscription, then your Claude subscription, then
  Gemini free.
- **Codex subscription** or **Claude subscription** uses that subscription and falls back to
  Gemini free while it is unavailable, for example after its usage limit. Your choice stays
  saved; Coach returns to your subscription once it is available again, at most about ten
  minutes after a failure.
- **Gemini free** uses only the free tier.

Before a subscription's first card, Coach reads the CLI's login status (`codex login status` or
`claude auth status`); when that is unclear, it sends one short "Reply OK" request on the
preparation model. Coach remembers the answer for about ten minutes. After a subscription's call
fails, for example on its usage limit or a timeout, Coach treats that subscription as unavailable
for the same ten minutes; logging in again or changing the CLI's settings ends the wait early.
A route that fails partway, for example on its quota or a timeout, leaves no card: Coach prepares
the text again from the start on the next route. A rejected text, for example one in another language, is not tried
again elsewhere. When every route fails, the **Coach** page shows one service failure with
**Retry**. Coach prints a line for every preparation that fails, and for every card made after a
switch, with the file that records each route it tried, its model and the reason it moved on.

`phrase-gym-coach --cli codex`, `--cli claude` or `--cli gemini` overrides the setting for that
Coach process: a subscription still falls back to Gemini free, and `--cli gemini` uses only the
free tier.

Both subscriptions use the same card rules in separate preparation and review calls: Codex runs
GPT-6.1 Sol and Claude runs Claude Opus 5.5, both at medium effort, whatever model you use
elsewhere. Each call uses your normal subscription login and runs in its own empty temporary
folder. Cards need no tools, so Coach keeps each call small: Claude may only read the call's own
task file and loads no MCP servers or project settings, and Codex skips project instructions,
plugins, apps and other tools the card does not need. Coach keeps each attempt's prompts, answers
and logs in an `attempts` folder inside its per-user cache folder, which also holds its voices,
or inside the folder named by `PHRASE_GYM_COACH_WORKSPACE` when that is set. A successful
attempt's folder is removed.

On Gemini free, Coach runs Gemini 4 Hydrogen at low effort and only checks your text: it confirms
the word or phrase and fixes an obvious typo. You then get a basic card that asks you to fill the
gap in your own sentence, even where the sentence changes the phrase's form (**She came up with a
plan** for **come up with**), or to recall the words from a partial form that shows their first
letters, the last letter of longer words and one `_` per hidden letter, such as **def_____ly** or
**o_ t__ f___e**; a partial-form card asks you to say the whole word or phrase. It has no
explanation or extra examples, and a German noun stays as you typed it, without an added
article. The card's instruction and Coach's reasons use your native language from Settings; a
corrected typo appears only in the **Coach** page, never on the card. Coach runs `agy` the way
news-recap does: one launch at a time, at least ten seconds apart, with its permission prompts
skipped, so the model's tools are not limited to its temporary folder, and with AI-credit
overage switched off. If Antigravity retires the model, Coach asks `agy` which models your free
account offers, without spending quota, and switches to a Gemini model at the same low effort. It
tries at most three and remembers the one that works, so later runs start on it. A paid or unknown
Antigravity tier stops the switch, and so do login, quota and network errors. Free-tier usage is
subject to a quota.

The planned `phrase-gym deploy` command reports that it is unavailable. The server never loads Coach:
`phrase-gym run` and its help need only the lean installation. Today Coach needs no libraries
beyond the server's, so the `coach` extra adds nothing yet; the `deploy` extra is reserved for
future provisioning.

For access from another device, see [private Tailscale access](private-access.md).
Keep a private [backup of your learning data](backup-and-restore.md).
