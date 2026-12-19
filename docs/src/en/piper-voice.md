# Coach’s voices

Coach generates reference audio for the complete revealed wording of new cards. Start it with
`phrase-gym-coach` (or `uv run phrase-gym-coach` in a source checkout). In the **Coach** panel
of **Settings**, choose the **English reference voice**. Settings apply as soon as you change them.

- **Qwen** is the English default, using Aiden on Apple silicon macOS 14+ with native Python
  3.13. Unsupported hosts use Piper. A Qwen setup or synthesis failure on a supported host
  appears in Coach with **Retry**.
- **Piper** deliberately selects Piper for English. Other languages choose automatically,
  independently of this setting.

On supported Macs, Coach prefers the same pinned Qwen model for these catalog languages:

| Language | Codec tag | Preset |
|---|---|---|
| English | `english` | Aiden |
| German | `german` | Aiden |
| Spanish | `spanish` | Aiden |
| French | `french` | Aiden |
| Italian | `italian` | Aiden |
| Korean | `korean` | Sohee |
| Portuguese | `portuguese` | Aiden |
| Russian | `russian` | Aiden |
| Chinese | `chinese` | Vivian |

Vivian and Sohee are the model's native Chinese and Korean presets. The learner selected
Aiden after comparing German Aiden, Ryan and Piper Thorsten. German keeps that audition's
neutral Standard German delivery instruction. Aiden also serves the other five languages,
which have no native preset in this model; their audible quality has not been accepted.
The [model's preset descriptions](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice)
explain its multilingual voices. Each call explicitly names the language and keeps its
transcript separate from delivery instructions. No new model is downloaded per language.

Serbian uses StyleTTS2 on supported Macs. Other catalog languages, and hosts without Qwen
support, retain Piper. Qwen failures on supported hosts require retry without Piper fallback.

Coach uses the setting when it claims a request. Cards already in your library keep their
saved references. Each backend runs locally, and downloaded voices can synthesize offline.

## Where the voices live

Everything Coach downloads for speech is in one folder:

| System | Folder |
|---|---|
| macOS | `~/Library/Application Support/io.github.andgineer.Phrase-Gym-Coach/` |
| Linux | `~/.local/share/io.github.andgineer.Phrase-Gym-Coach/` |
| Windows | `%LOCALAPPDATA%\io.github.andgineer.Phrase-Gym-Coach\` |

| Inside it | What |
|---|---|
| `models/qwen-…` | Qwen model |
| `models/styletts-…` | Serbian StyleTTS2 model |
| `models/voices/` | Piper voices, one folder per voice |
| `qwen-mlx-audio-…`, `styletts2-serbian-…`, `piper-…` | private runtimes |
| `piper-voice.json` | Piper voice file |

Other programs on the computer can read the models from there instead of downloading their own
copy. When Coach starts, it moves models from its cache folder, where earlier versions kept them,
into `models`, so nothing is downloaded again.

## Qwen setup

The first card that uses Qwen downloads about 3.08 GB of model files from Hugging Face
and about 104 MB of runtime wheels from PyPI. Coach prints a message during each step. MLX and
its dependencies install in the private `qwen-mlx-audio-0.5.9` runtime in the same per-user
application data folder as the Piper voice file below. The model is in
`models/qwen-41d3337e8b7f2843a75841595fc14e4b9a7a4b96`.
Coach limits download size and time, checks the pinned SHA-256 values, and activates the runtime
and model only after verification. Qwen produces a mono 16-bit PCM WAV at its native 24 kHz.

If the log names a corrupt Qwen runtime or model folder,
remove that folder so Coach can fetch it again. Qwen failures appear in the **Coach** page
with **Retry**; no Piper audio is substituted on a supported host.

To require Qwen for English, use the [Settings API](reference.md). Read `GET /api/settings`,
set `coach_speech_backend` to `qwen`, and `PUT` the updated settings document to
`/api/settings`. Qwen errors then appear as retryable failures. Set `coach_speech_backend` to
`auto` to prefer Qwen where the host supports it, or to `piper` to select Piper for English.

## Serbian voice

New Serbian Coach cards use the locally running StyleTTS2 male preset `businessman` on Apple
silicon Macs with macOS 14+ and native Python 3.13. The learner accepted this voice after
rejecting Piper's pronunciation and stress. Existing cards keep their saved audio. Linux,
Windows and other unsupported hosts continue to use Serbian Piper.

First use downloads about 304 MB (290 MiB) of model files and a separate CPU runtime from
PyPI. The model, inference code, G2P and voice weights come from
[`adlinga/styletts2-76m-serbian`](https://huggingface.co/adlinga/styletts2-76m-serbian/tree/5b451e8a938f94b4c38b6158fc72be74c67a0a09)
at revision `5b451e8a938f94b4c38b6158fc72be74c67a0a09`. All files and dependency artifacts
are pinned by size and SHA-256. All runtime packages use binary wheels except pure Python
`docopt`, built locally from pinned source using pinned build tools without network resolution.
No compiler is required. Nothing is added to Phrase Gym's web environment.

The private runtime is `styletts2-serbian-1` beside the Piper runtime below. The model folder is
`styletts-5b451e8a938f94b4c38b6158fc72be74c67a0a09` in `models`. Setup activates
only complete verified folders. Synthesis runs offline on CPU with a 180-second limit and
produces mono 16-bit PCM WAV at 24 kHz. No audio plays during setup.

If setup or synthesis fails on a supported Mac, Coach shows a service failure with **Retry**;
it does not fall back to Serbian Piper. Check network access and disk space for setup errors.
For a checksum or runtime-verification error, remove only the named runtime or model folder
and retry. Existing references, recordings and other voices remain in place.

## Piper setup

The first card that uses Piper installs its runtime. The first card that uses it in each
learning language downloads Piper's voice for that language. Coach prints its progress:

```text
Coach is installing its Piper speech runtime once; this card takes a few minutes.
Coach is downloading the Serbian voice sr_RS-serbski_institut-medium (77 MB) once; this card takes longer.
```

A language you never practise is never downloaded. Later cards reuse everything. Each language
has one voice chosen from Piper's published voices and pinned by checksum; languages whose voices
need more than Piper's built-in espeak-ng text conversion, such as Japanese, are not offered.

| What | macOS | Linux |
|---|---|---|
| Voice file `piper-voice.json` | `~/Library/Application Support/io.github.andgineer.Phrase-Gym-Coach/` | `~/.local/share/io.github.andgineer.Phrase-Gym-Coach/` |
| Piper runtime `piper-1.8.0` (about 175 MB) | the same folder as the voice file | the same folder as the voice file |
| Voices (about 64 MB each) | `models/voices/` in the same folder | `models/voices/` in the same folder |

Windows uses the folder listed in [Where the voices live](#where-the-voices-live).

The runtime is a private Python environment with the same Python minor version as Phrase Gym and
exactly these packages, installed from binary wheels without dependency resolution and then checked
with `pip check`: `piper-tts==1.8.0`, `onnxruntime==1.31.0`, `flatbuffers==25.12.19`,
`numpy==2.5.4`, `packaging==25.0`, `pathvalidate==3.3.1` and `protobuf==7.36.2`. Coach installs
them only from PyPI, whatever index your pip settings name, and only wheels whose SHA-256 Coach
already knows: the files PyPI publishes for Python 3.13 on Apple Silicon macOS 14 or later, x86_64
and arm64 Linux with glibc, and x86_64 Windows. `onnxruntime` 1.31.0 publishes no Python 3.13 wheel
for Intel Macs or older macOS, so automatic setup fails there. Proxy settings in `HTTPS_PROXY`
still apply. The runtime is built in a temporary folder and moved into place only when complete.

Coach downloads each voice from its pinned revision of Piper's voice collection. Downloads
are limited to the expected file size and to ten minutes. Coach keeps each file only when its
SHA-256 matches. The English and German files below use revision `v1.0.0`.

| Language | File | SHA-256 |
|---|---|---|
| English | `en_US-ljspeech-medium.onnx` | `6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22` |
| English | `en_US-ljspeech-medium.onnx.json` | `141d612cc0a95ed7efc1ca936b845c2364967f2e9217c5dbfcf69fc4d6c65860` |
| German | `de_DE-thorsten-medium.onnx` | `7e64762d8e5118bb578f2eea6207e1a35a8e0c30595010b666f983fc87bb7819` |
| German | `de_DE-thorsten-medium.onnx.json` | `974adee790533adb273a1ac88f49027d2a1b8f0f2cf4905954a4791e79264e85` |

If a downloaded voice is missing or no longer matches its SHA-256, Coach
downloads that file again on its next card.

## Piper troubleshooting

A failed download or installation is never used. Coach removes its temporary file or folder; only a
forced stop can leave a hidden `.download-…` file or `.piper-1.8.0-…` folder behind, which you may
delete. The card shows the reason in the
**Coach** page with **Retry**, and the other language keeps working. A file with a different
SHA-256 is deleted and reported.

Piper's pronunciation data must stay within a path of 159 bytes. With an unusually long home
folder Coach reports that the runtime folder is too long; use a manual setup in a shorter folder
as described below.

Coach never replaces a voice file you already have. A voice file that lacks a learning language
gets that language's pinned voice added and keeps everything else. A voice file Coach cannot read
is reported in the **Coach** page and left untouched: correct it, or move it away so Coach creates
a new one. A voice file written for an earlier Coach that names a single English voice at its top
level is reported as the old single-voice format: keep `executable` and `runtime_version` where
they are and move the other fields under `voices.en`.

## Manual Piper setup

To use your own Piper environment, other voices or another location, set
`PHRASE_GYM_PIPER_CONFIG` to the absolute path of a voice file with one entry per learning
language:

```json
{
  "executable": "/absolute/path/to/piper/bin/python",
  "runtime_version": "1.8.0",
  "voices": {
    "en": {
      "model": "/absolute/path/to/en_US-ljspeech-medium.onnx",
      "model_sha256": "6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22",
      "config": "/absolute/path/to/en_US-ljspeech-medium.onnx.json",
      "config_sha256": "141d612cc0a95ed7efc1ca936b845c2364967f2e9217c5dbfcf69fc4d6c65860",
      "voice": "en_US-ljspeech-medium",
      "locale": "en-US"
    },
    "de": {
      "model": "/absolute/path/to/de_DE-thorsten-medium.onnx",
      "model_sha256": "7e64762d8e5118bb578f2eea6207e1a35a8e0c30595010b666f983fc87bb7819",
      "config": "/absolute/path/to/de_DE-thorsten-medium.onnx.json",
      "config_sha256": "974adee790533adb273a1ac88f49027d2a1b8f0f2cf4905954a4791e79264e85",
      "voice": "de_DE-thorsten-medium",
      "locale": "de-DE"
    }
  }
}
```

The runtime is any Python environment with the packages listed above, for example:

```bash
PIPER=/absolute/path/to/piper
python3.13 -m venv "$PIPER"
"$PIPER/bin/python" -I -m pip install --no-deps --only-binary=:all: \
  piper-tts==1.8.0 onnxruntime==1.31.0 flatbuffers==25.12.19 numpy==2.5.4 \
  packaging==25.0 pathvalidate==3.3.1 protobuf==7.36.2
"$PIPER/bin/python" -I -m pip check
```

Coach adds the pinned voice for a learning language missing from that file when it first needs it.

## Piper synthesis checks

Coach verifies the exact installed `piper-tts` version against `runtime_version`, each voice's
model/config hashes, and that the voice's locale matches the catalog locale for its learning
language, such as `sr-RS` for Serbian. Coach streams the selected interpreter's output under
hard 8 MiB audio, 64 KiB diagnostic, and 60-second limits, terminates a process that exceeds a
bound, and sends WAV references to the Phrase Gym API for atomic publication.
