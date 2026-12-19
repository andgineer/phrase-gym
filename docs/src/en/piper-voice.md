# Coach’s voices

[Coach](coach.md) makes the example audio on your computer. It downloads a voice the first
time it needs it, then reuses it. You can listen to saved examples even when Coach is off.

## Choose an English voice

In **Settings** → **Coach** → **English reference voice**, choose **Qwen** (the default)
or **Piper**. On a supported Mac, Qwen uses Aiden. Choose Piper if you prefer a smaller
download. On other computers, the default uses Piper.

Coach uses the choice in effect when it starts each request. Your existing cards keep
their audio. This setting leaves other languages and recordings supplied with a course
unchanged.

## Voices and download sizes

A supported Mac has Apple silicon, macOS 14 or later and native Apple silicon Python 3.13.

| On a supported Mac | Voice | First download |
|---|---|---|
| English by default, German, Spanish, French, Italian, Portuguese and Russian | Qwen Aiden | About 3.08 GB plus 104 MB for setup, shared by all Qwen voices |
| Chinese and Korean | Qwen Vivian and Sohee respectively | Same Qwen download |
| Serbian | StyleTTS2, male voice | About 304 MB plus setup files |
| Other available languages and English with Piper selected | Piper | About 175 MB once, plus about 64 MB per language |

## Piper setup

Coach also uses Piper on computers without Qwen or the Serbian voice. Automatic Piper
setup supports the Macs above, Linux with glibc on x86-64 or ARM64, and 64-bit x86 Windows.
It’s unavailable on Intel Macs and older macOS versions.

You don’t need to download voices yourself. The first card in each language can take
longer. Follow the download in the [Coach terminal or log](coach.md#if-a-card-is-missing).

## Where the voices live

Coach keeps downloaded speech files separate from [your library](backup-and-restore.md).

| System | Coach folder |
|---|---|
| macOS | `~/Library/Application Support/io.github.andgineer.Phrase-Gym-Coach/` |
| Linux | `~/.local/share/io.github.andgineer.Phrase-Gym-Coach/` |
| Windows | `%LOCALAPPDATA%\io.github.andgineer.Phrase-Gym-Coach\` |

Look in `models` for Qwen, the Serbian voice and Piper’s `voices` folder.
Older installations may still have these downloads in the Coach cache. If Coach reports
that it’s moving them, let it finish. You don’t need to download them again.

## If a voice fails

1. Check the internet connection and free disk space. The first download can take several
   minutes. Check the Coach log to see which voice or file needs attention.
2. If the error identifies a damaged model or incomplete installation, stop Coach and move
   only the named folder aside. Keep the rest of the Coach folder and your library in place.
   If Coach can’t read `piper-voice.json`, keep a copy and move the file aside to let Coach
   create a new one.
3. [Restart Coach](coach.md#start-coach) and press **Retry** on the request. On a supported
   Mac, a Qwen or Serbian voice failure waits for you to retry. To switch English to Piper,
   change the setting before retrying.

## Manual Piper setup

If Piper reports that the folder name is too long, it needs a separate installation under
a shorter path. The [technical instructions](https://github.com/andgineer/phrase-gym/blob/main/specs/coach-speech.md#manual-piper-setup)
also covers custom voices and older voice files.
