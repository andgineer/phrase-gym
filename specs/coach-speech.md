# Coach speech runtimes

The [reference speech decision](decision-external-preparation-agent.md#reference-speech)
defines voice selection and when publication can proceed. The
[learner guide](../docs/src/en/piper-voice.md) covers voice choices, download sizes and
download recovery. This document covers reproducible provisioning and synthesis.

## Isolation and storage

Speech dependencies belong in private per-user environments. Keep them out of server startup
and the server dependency lock. Provision only the selected backend and language, before
spending provider quota on a card. Synthesis must work offline after provisioning.

Keep weights in `models/` beside the runtimes in the [Coach data directory](../src/phrase_gym/coach/paths.py).
They must survive cache eviction and remain readable in place by other local programs.
When migrating an earlier cache, activate a complete destination before removing the source.
Update Piper paths only for files that actually moved. Preserve existing destinations and
custom voice entries. The [workspace override](development.md#running-coach-from-source)
doesn’t relocate speech files.

[Model downloads](../src/phrase_gym/coach/voice_download.py) use HTTPS throughout, including
redirects. Enforce the manifest size, SHA-256 and a ten-minute transfer deadline.
A staging file or incomplete environment must never look installed. Only activate verified
artifacts. Keep the pins with the code that consumes them.

| Backend | Authoritative artifacts |
|---|---|
| Qwen | [Model and revision](../src/phrase_gym/coach/qwen_model.py), [files](../src/phrase_gym/coach/qwen_model_files.json), [MLX wheels](../src/phrase_gym/coach/qwen_wheels.json) |
| Serbian StyleTTS2 | [Model and revision](../src/phrase_gym/coach/styletts_model.py), [files](../src/phrase_gym/coach/styletts_model_files.json), [runtime artifacts](../src/phrase_gym/coach/styletts_wheels.json) |
| Piper | [Language catalog](../src/phrase_gym/contracts/learning_languages.json), [wheel hashes](../src/phrase_gym/coach/piper_wheels.py) |

## Synthesis constraints

Run synthesis in a [bounded subprocess](../src/phrase_gym/coach/bounded_process.py).
Allow 8 MiB including the WAV header and 64 KiB of diagnostics, with a 180-second synthesis
timeout for Qwen and StyleTTS2 and 60 seconds for Piper. Validate the
[reference format](../src/phrase_gym/contracts/reference_wav.py) before publication.
A rejected or incomplete take must never become a reference.

### Qwen

Use the [language profiles](../src/phrase_gym/coach/qwen_profiles.py) for codec tags,
speakers and delivery. Keep instructions separate from the complete transcript. The
[English conversational example](../docs/common/agent-add-phrases.md#recommended-local-voice-for-conversational-english)
illustrates the intended delivery. Preserve native 24 kHz mono 16-bit PCM. A take that fills
the token budget may be truncated. Retry it once with a larger bounded budget and fail if
the second take also reaches the limit.

### Serbian StyleTTS2

Use the pinned upstream [Serbian model](https://huggingface.co/adlinga/styletts2-76m-serbian/tree/5b451e8a938f94b4c38b6158fc72be74c67a0a09)
with its inference code, grapheme-to-phoneme conversion and `businessman` weights. Verify
the code as well as the weights before execution. The [runtime installer](../src/phrase_gym/coach/styletts_runtime.py)
uses binary wheels except for pure Python `docopt`, built from pinned source with pinned
tools without network resolution. CPU synthesis uses two threads and produces mono
16-bit PCM at 24 kHz.

The runtime needs Python 3.13 and supports Apple silicon on macOS 14 or later, Linux with
glibc 2.28 or later on x86-64 or ARM64, and 64-bit x86 Windows. PyTorch publishes no current
Intel Mac build. Linux and Windows use PyTorch’s own CPU builds because PyPI’s Linux build
requires the CUDA packages. Synthesis peaks at about 1.3 GB of memory.

The [speech workflow](../.github/workflows/serbian_speech.yml) installs the pinned runtime on
Linux and Windows and synthesizes real sentences whenever this code or its pins change. It must
reproduce the duration of the accepted macOS voice. Require the same before enabling another
platform.

### Piper

The [installer](../src/phrase_gym/coach/piper_runtime.py) uses the application’s Python
minor version, isolated pip, the PyPI index, hashed binary wheels with dependency resolution
disabled and `pip check`. Proxy settings can still apply. The pinned ONNX Runtime wheel
limits automatic setup on macOS to Apple silicon on macOS 14 or later.

Regenerate the [catalog](../src/phrase_gym/contracts/learning_languages.json) with
[the catalog generator](../scripts/generate_language_catalog.py). Prefer a medium,
single-speaker voice matching the locale. Only include languages that work with the
built-in espeak-ng conversion. The espeak-ng data path must fit in 159 bytes, so keep
the runtime directly under the data directory. Use a shorter custom path if necessary.

## Manual Piper setup

For a custom interpreter, use a short absolute path and the versions from the wheel pins.
This example assumes a Unix shell and Python 3.13.

```bash
PIPER=/absolute/path/to/piper
python3.13 -m venv "$PIPER"
"$PIPER/bin/python" -I -m pip install --no-deps --only-binary=:all: \
  piper-tts==1.8.0 onnxruntime==1.31.0 flatbuffers==25.12.19 numpy==2.5.4 \
  packaging==25.0 pathvalidate==3.3.1 protobuf==7.36.2
"$PIPER/bin/python" -I -m pip check
```

Set `PHRASE_GYM_PIPER_CONFIG` to the absolute path of a JSON file before launching
`phrase-gym-coach` in that shell. The background service installer does not copy this
variable from the shell. To use catalog voices with a custom interpreter, supply an empty
`voices` object. Coach adds missing languages on demand and preserves custom entries.

For custom voices, replace the paths below. The hashes shown apply to the catalog’s
English and German files. Supply matching hashes for any replacement model and config.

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

Keep `executable` and `runtime_version` at the top level when migrating a single-voice file.
Move its English voice fields under `voices.en`. An unreadable file must remain untouched.
[Piper synthesis](../src/phrase_gym/coach/piper_speech.py) checks the runtime version,
both file hashes and the locale declared by the model configuration against the catalog.
