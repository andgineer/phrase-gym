# Restore a backup with one command

**Goal:** after losing the server or damaging the library, one command on the learner's
computer brings back lessons, progress, example audio and recordings from a nightly backup.

**Today** restoring is manual: download the backup folder, unpack a database copy, rename it,
then deploy to an empty server. The guide does not say how to restore when the server still
has a damaged library. Nightly backups are checked for damage, but no automated test takes one
all the way to a running server.

1. **Command.** Add `phrase-gym restore <host>`. It lists the available dates and restores the
   newest by default; an option picks an older one.
2. **Source.** Read the cloud folder from the learner's computer, because a lost server takes
   its own cloud access with it. Also accept the checked archive that the morning copy keeps,
   so a restore works without the cloud disk.
3. **Check first.** Unpack into a temporary folder and run the existing library check. A damaged
   or incomplete backup stops before the server changes, and the message names the date to try
   next.
4. **Empty server.** Reuse the existing first deployment with a library.
5. **Server with a library.** Reuse the existing switch: install the restored library beside
   the current one, keep the address, return automatically if it fails to start, and allow
   `--rollback`. Before switching, show the date of the backup and that later practice will
   be missing, and require an explicit confirmation option.
6. **Backups afterwards.** The restored library gets a working nightly backup in its own folder,
   or the command says plainly that none is set up. The source backup is never changed.
7. **Interrupted deletions.** Library transfer refuses a database that still has files waiting
   for removal. A nightly snapshot can contain that state, so restore must handle it itself.
8. **Guide.** Replace the manual steps in `docs/src/*/backup-and-restore.md` with the command.
   Update [Backup and restore](../architecture.md#backup-and-restore).

## Acceptance

- An automated test makes a nightly backup, restores it to an empty server and compares
  phrases, schedules, settings and every audio file with the original.
- Further tests cover a server with a library, an older date, a damaged backup, missing audio,
  waiting deletions and a failed start that returns to the current library.
- One rehearsal restores the learner's newest real backup to a separate local copy, opens a
  lesson, plays a saved recording and grades a card there. The live server stays untouched.
- Run the [implementation gate](../../AGENTS.md#done-gate).
