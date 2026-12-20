# Install Phrase Gym

On macOS or Linux, [install uv](https://docs.astral.sh/uv/getting-started/installation/)
and run these commands in a terminal.

```bash
uv tool install 'phrase-gym[coach]' --upgrade --python 3.13
phrase-gym run
```

Open <http://127.0.0.1:8000>. Leave the terminal open while you practise.
For recording and playback, use a browser on macOS.

Press **Ctrl+C** to stop. Next time, run just `phrase-gym run`.
To upgrade, [back up your library](backup-and-restore.md) and repeat the install command.

## Optional Coach setup

Coach turns text into exercises. You can [import a complete lesson](importing-phrases.md)
without it.

Sign in to [Codex CLI](https://developers.openai.com/codex/cli),
[Claude Code](https://docs.anthropic.com/en/docs/claude-code) or
[Antigravity CLI](https://antigravity.google/) on the same computer.
By default, Coach tries them in that order.
Antigravity uses Gemini free for simpler cards.

Coach sends text to the provider and keeps your recordings local.
**Gemini free requires extra trust.**
Antigravity runs without permission prompts and can access other files on your computer.
This also applies if Coach falls back to Gemini free when a subscription is unavailable.

In a second terminal, run `phrase-gym-coach`. The first card may take a few minutes
while [the voice downloads](piper-voice.md).

To start Coach at login, stop it with **Ctrl+C** and run `phrase-gym-coach install`.
Undo this with `phrase-gym-coach uninstall`.
