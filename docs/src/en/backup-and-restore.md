# Back up your library

Let recordings finish uploading on every device. Stop Phrase Gym and Coach with
**Ctrl+C**. For a background Coach, use `phrase-gym-coach uninstall`.

Copy the **entire data folder** printed when Phrase Gym started. Keep the copy private.
Automatic database backups during upgrades leave out recordings and example audio.

To restore, stop both programs again. Rename the current folder so you can go back.
Copy the backup into its place and [restart Phrase Gym](installation.md) with the same version.
Check your lessons and audio before restarting Coach.

To check a library or an unpacked backup, run the command below. It confirms that the database
and all its audio are intact. Without a folder it checks the library on this computer.

```bash
phrase-gym check-library "/path/to/phrase-gym"
```

## Phrase Gym on a server

[A server you deployed](private-access.md) can back itself up every night while it runs.
Connect [rclone](https://rclone.org/docs/) on the server to your cloud disk, then run this
on your computer with your own server address and folder:

```bash
phrase-gym backup ubuntu@203.0.113.10 --remote yandex:Backup/phrase-gym
```

Without `--remote` the command keeps the folder already in use. After you
[replace the library](private-access.md#replace-the-library-on-the-server), each library has
its own folder.

The first backup starts at once. The folder receives all your audio and a compressed copy of
the database for each night. Older database copies are thinned out; audio is never removed,
even after you delete a recording in the app.

To restore, download the folder, unpack the database copy you need with `zstd -d` and name it
`phrase-gym.sqlite3` beside `references` and `recordings`. Then deploy to an empty server with
`--library` and that folder.
