# Coach Qwen speech backend

Make **Aiden conversational** the default for newly generated English Coach references on
supported Apple silicon Macs. Keep Piper selectable for English and as the default for
German. Use Piper for English when the default Qwen route is unavailable. Existing cards
continue to use their saved recordings.

## Selected voice

Use the [auditioned Aiden profile](../../docs/includes/agent-add-phrases.md#recommended-local-voice-for-conversational-english).
Pin `mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-8bit` at revision
`41d3337e8b7f2843a75841595fc14e4b9a7a4b96` with `mlx-audio==0.5.9`,
`speaker="Aiden"`, `language="english"`, and `temperature=0.55`. Use
`max_tokens=65` for the short audition lines, with a bounded budget that grows for longer
examples. Keep the transcript verbatim and give the model a separate speaking instruction
for connected American English at a casual conversational pace. Use a short intent-specific
instruction when context supports it. Use the model's native tempo. Record seeds in audition
fixtures for reproducibility and leave the runtime free to regenerate a flawed take.

## Implementation

1. Give the Coach worker a speech interface that supports voice preflight and synthesis.
   Adapt the existing Piper implementation to it and add a Qwen implementation. Keep
   card preparation and the server's existing publish contract independent of the backend.
2. Add a backend setting for Coach with `auto`, `qwen`, and `piper` choices. Default to
   `auto`, which uses Qwen for English where the local runtime is supported and Piper for
   German or on unsupported hosts. An explicit Piper choice uses the existing Piper
   configuration and installed voices. An explicit Qwen choice for English reports a
   retryable speech setup or synthesis failure if Qwen is unavailable. German continues
   to use Piper.
3. Provision the pinned MLX runtime and Qwen weights lazily in Coach's per-user runtime
   and cache directories. Verify the runtime and model artifacts before activation.
   Download into temporary files with size and time bounds, then publish the verified
   cache atomically. Use cached weights for offline inference. Keep MLX and the model
   off the server and out of its core dependencies.
4. Have Qwen produce one mono 16-bit PCM WAV at its native 24 kHz for the complete
   revealed card text. Bound synthesis time, output size, and any retry. Validate the WAV before publication.
   For `auto`, use Piper if Qwen setup or synthesis fails, and log the selected backend
   and reason. If neither backend can provide valid audio, use the existing retryable
   Coach failure path. Preserve the request identity and prepare each card once.
5. Publish the selection, setup and fallback behavior in Coach's voice documentation.
   Update the [reference speech decision](../decision-external-preparation-agent.md#reference-speech),
   the [application boundary](../architecture.md#application-boundary), and the external
   import guide when the new default ships.

## Acceptance

- Test default English routing on supported and unsupported hosts, German routing,
  explicit Piper selection, Qwen fallback, and terminal failure when both backends fail.
  Exercise the worker's normal entry point with fake synthesis and check that successful
  references publish once. Test cache reuse, corrupted artifacts, and truncated or
  invalid audio. Keep automated tests silent.
- On the target Mac, generate the release check-in, the tactful deadline concern,
  and a longer approved example with Qwen. Compare wording, rhythm, and intonation
  with the Aiden audition and the Piper baseline. Confirm the chosen pacing in attended
  listening and record synthesis time separately from download time.
- Verify that an English card reaches the library with Qwen audio through Coach and
  that Piper can still publish an English card. Run the applicable
  [repository gate](../../AGENTS.md#done-gate) before delivery.
