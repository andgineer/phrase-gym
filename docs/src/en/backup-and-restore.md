# Back up and restore your library

A full backup keeps your phrases, schedules, settings, waiting Coach requests, example
audio and saved recordings together. Store it somewhere private.

## Before you copy anything

1. Finish recording. Check each device you used for [pending uploads](recordings.md#if-a-recording-wont-save)
   and let them finish. A recording saved only on a phone won’t be in the server backup.
2. Stop Coach. Press **Ctrl+C** in its terminal, or run `phrase-gym-coach uninstall`
   if you [installed the background service](coach.md#run-coach-in-the-background).
   This keeps your data and voices.
3. Note the data folder printed when Phrase Gym started. Stop the server with **Ctrl+C**.
   If you used `--data-dir`, use that exact folder.

## Make a backup

Copy the **entire data folder** to a new, dated folder. You can use your file manager.
The default folder is `~/Library/Application Support/phrase-gym` on macOS and
`~/.local/share/phrase-gym` on Linux. Use the path from the terminal if it differs.

For example, these commands make a dated copy on a Mac with the default folder.

```bash
DATA_DIR="$HOME/Library/Application Support/phrase-gym"
BACKUP_DIR="$HOME/Phrase Gym backups/phrase-gym-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$(dirname "$BACKUP_DIR")"
cp -Rp "$DATA_DIR" "$BACKUP_DIR"
```

Check that the copy contains `phrase-gym.sqlite3`, any accompanying `-wal` and `-shm`
files, and the `references/` and `recordings/` folders if present. Keep a separate copy
on another drive if you want protection against loss of this computer.

If you’re upgrading, leave both programs stopped until the upgrade finishes. Otherwise,
[restart Phrase Gym](installation.md#start-and-stop) and, if you use it, [Coach](coach.md#start-coach).
For a background Coach, repeat `phrase-gym-coach install` with your original options.

## Restore a backup

1. [Stop Coach and Phrase Gym](#before-you-copy-anything) again.
2. Rename the current data folder and keep it as a fallback. Copy the entire dated backup
   into the original location under the original name. If the copy fails, keep both the
   backup and the fallback untouched.
3. Start the same compatible Phrase Gym version. Check your lessons, phrase counts and
   progress. Open a few phrases in **Library** and check due dates, example playback and
   saved recordings. Start Coach again when you’re satisfied with the restored library.

## Automatic copy before an upgrade

When an upgrade needs to change the database, Phrase Gym first saves a copy beside it
named `phrase-gym-schema-<old version>-<date and time>.sqlite3`. This copy covers the
database alone. Keep a full backup for the audio files. If Phrase Gym can’t read the
database version, it stops and leaves the data in place.

To return to the previous version immediately after an upgrade, stop both programs and
keep a full copy of the current folder. Move `phrase-gym.sqlite3` and any `-wal` and
`-shm` files aside together. Copy the automatic backup to `phrase-gym.sqlite3` and start
the previous version. Changes made since the backup won’t appear in that copy.
