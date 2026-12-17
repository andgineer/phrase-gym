# Improvement backlog

These ideas are unscheduled and listed in rough priority order. Move an idea to the [delivery ladder](implementation-plan.md) only when everyday use reveals a concrete need.

1. **Recreate a card** when [correcting a phrase](../decision-external-preparation-agent.md#repair-and-scope) through Coach or the external agent becomes cumbersome.
2. **Per-language proficiency** in Settings when the learner's [stated levels](../decision-personal-preferences.md) change.
3. **[Slot systems](#slot-systems)** if complete examples and varied cues make a useful pattern difficult to practise.
4. **Backup and restore controls** for the [stopped-app procedure](../architecture.md#backup-and-restore).
5. **Linux browser audio** if the learner needs playback and recording on Linux. [Server compatibility](../architecture.md#application-boundary) is a separate concern.
6. **Gemini subscription** only with confirmed access and [measured preparation quality](../decision-external-preparation-agent.md#preparation-by-provider).

## Slot systems

A slot is a part of an expression that can vary. In **talk [someone] into [doing something]**, the learner might say “I talked him into joining us” or “She talked me into staying longer.” A slot system would represent the shared pattern and specify which parts can change.

Keep using [complete examples and varied cues](../decision-targeted-drilling.md#phrases). No editor, import format change or implementation is scheduled.
