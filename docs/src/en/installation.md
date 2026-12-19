# Install and open Phrase Gym

Phrase Gym runs on your computer and opens in a browser. You can run the server on macOS
or Linux. For recording and playback, use a browser on macOS. To use the same library on
your phone, set up [private access](private-access.md) after installation.

## Install

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run this command
in a terminal to install [Phrase Gym](https://pypi.org/project/phrase-gym/) with Coach and Python 3.13.

```bash
uv tool install 'phrase-gym[coach]' --upgrade --python 3.13
```

If you only need the server for practice and complete lesson imports, use
`uv tool install phrase-gym --upgrade --python 3.13`. If your terminal cannot find
`phrase-gym` after installation, run `uv tool update-shell` and open a new terminal.

If you already use pipx, you can install with `pipx install --python python3.13 'phrase-gym[coach]'`.

## Start and stop

```bash
phrase-gym run
```

Leave that terminal open and visit <http://127.0.0.1:8000> on the same computer.
In [Settings](settings.md), check your languages and learning timezone before adding cards.

The terminal shows the folder containing your library and recordings. Keep that path for
[backups](backup-and-restore.md). To use a different folder or port, see `phrase-gym run --help`.
Use the same folder each time you start Phrase Gym.

You can practise saved material without internet access while the server is running.
To stop the server, let pending recordings finish saving, then press **Ctrl+C** in its terminal.
Run `phrase-gym run` again to reopen your library.

## Preparation with Coach

To turn typed text into cards, [set up Coach](coach.md) on the same computer.
You can [send a phrase](importing-phrases.md#type-a-phrase-or-word-for-coach) while Coach is
stopped. Phrase Gym keeps the request until Coach starts.

### Coach provider

Choose [which account prepares cards](coach.md#coach-provider) under **Settings** → **Coach**.
Check how the free option works before you send your first phrase.

### Coach in the background

[Start Coach at login](coach.md#run-coach-in-the-background) if you’d like it to pick up
requests without keeping a second terminal open.

## Upgrade

[Back up your library](backup-and-restore.md) first. With Phrase Gym and Coach stopped,
repeat the uv install command above or run `pipx upgrade phrase-gym` if you used pipx.
Restart Phrase Gym and Coach. Check the version beside **Sync** or run `phrase-gym --version`
in a terminal.
