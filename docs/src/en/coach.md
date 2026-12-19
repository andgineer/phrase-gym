# Set up Coach

Coach turns the text you send into cards with reference audio. It runs on the same computer
as Phrase Gym. You can study existing cards and import lessons with complete audio while
Coach is stopped.

## Connect an account

[Install Phrase Gym with Coach](installation.md#install), then install and sign in to at
least one of these command-line tools on that computer.

| Tool | Sign in with |
|---|---|
| [Codex CLI](https://developers.openai.com/codex/cli) | Your ChatGPT subscription. Run `codex login`. |
| [Claude Code](https://docs.anthropic.com/en/docs/claude-code) | Your Claude subscription. Run `claude` and sign in. |
| [Antigravity CLI](https://antigravity.google/) | A free Google account. Sign in once with `agy`. |

Coach uses your normal login and included quota. It never uses paid API access.
It sends your text and language choices to the provider. Reference speech is generated
on your computer. Your microphone recordings stay out of these requests.

**Before using Gemini free**, be aware that Coach runs Antigravity without permission
prompts. Its tools can access files outside the folder for the current request. This
also applies when Coach falls back to Gemini free from a subscription.

## Start Coach

Leave [Phrase Gym running](installation.md#start-and-stop) and open a second terminal.

```bash
phrase-gym-coach
```

When Coach says it’s waiting for work, [send a phrase](importing-phrases.md).
Keep the terminal open. A card can take a few minutes, especially while Coach
[downloads a voice](piper-voice.md) for the first time. You can follow progress in the
terminal. Press **Ctrl+C** to stop Coach.

If you use a different local port, match it with
`phrase-gym-coach --url http://127.0.0.1:8001`. To prepare at most one waiting request
and exit, run `phrase-gym-coach --once`.

## Coach provider

Choose **Settings** → **Coach** → **Coach provider**. This setting applies to all languages.

| Choice | Accounts Coach tries, in order |
|---|---|
| **Autodetect** (default) | Codex, Claude, then Gemini free |
| **Codex subscription** | Codex, then Gemini free |
| **Claude subscription** | Claude, then Gemini free |
| **Gemini free** | Gemini free only |

Coach switches when a service is unavailable, for example after you reach a usage limit.
Your choice stays saved. If Coach rejects the text itself, check the reason in **Coach**.

**Subscription cards** can include new situations, hints and explanations. A German
noun can include its article, such as **die Tür**, and help with gender and plural.

**Gemini free** checks the wording and can fix an obvious typo. Its simpler cards use a
gap in your own sentence or show some letters, like `o_ t__ f___e` for “on the fence”.
Say the whole expression. These cards have no extra examples or explanations. Include
the article yourself when sending a German noun.

For one run, `phrase-gym-coach --cli codex`, `--cli claude` or `--cli gemini` overrides
the saved choice. The same fallback rules apply.

## Run Coach in the background

Stop the foreground Coach with **Ctrl+C**, then register it for your user account.

```bash
phrase-gym-coach install
```

Coach starts now, restarts if it quits unexpectedly and starts again when you log in.
Keep running the Phrase Gym server separately. To change the port or provider override,
repeat the install command with `--url` or `--cli`. Repeat it after moving or installing
a command-line tool so Coach can find it.

- On **macOS**, keep Coach enabled in **System Settings** → **Login Items & Extensions**.
- On **Linux**, `systemctl --user stop phrase-gym-coach` stops it until your next login.
  To run it without a login session, use `loginctl enable-linger`.
- On **Windows**, look for **Phrase Gym Coach** in Task Scheduler. It runs without a
  console window.

To stop the background service and remove its registration, run `phrase-gym-coach uninstall`.
Your library, voices and logs stay in place.

## If a card is missing

1. Check that Phrase Gym and Coach are running on the same computer and port. Press
   **Sync** and check [Coach results](importing-phrases.md#check-a-coach-result).
2. Read the Coach terminal or the background log. The install command prints its path.
   By default it’s `logs/coach-service.log` in the [Coach folder](piper-voice.md#where-the-voices-live).
   Keep logs and files from failed attempts private because they can contain your text.
3. Check the provider login, quota and internet connection. Coach can remember a service
   failure for about ten minutes. For a [voice error](piper-voice.md#if-a-voice-fails),
   check the download and available space.
4. After fixing the problem, press **Retry** on the failed request in **Coach**.
