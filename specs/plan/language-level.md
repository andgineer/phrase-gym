# Set the level of each language

**Goal:** the learner states a level for each learning language in Settings, and Coach
prepares new cards for it.

**Why:** Coach writes and reviews every full card for a stated level, but the levels are
fixed in its code: B2+ for English and A1 for every other language. A learner who
progresses in German keeps getting A1 cards, and another learner's English is assumed to
be B2+.

1. **Settings.** Each row of the **Languages** panel gets a level choice beside its
   translation choice: A1, A2, A2+, B1, B1+, B2, B2+, C1 or C2. It applies at once, like
   the other choices. Add no explanatory text.
2. **Starting values.** An existing profile keeps what Coach uses now: B2+ for English and
   A1 for the rest. A newly added language and a new profile start at A1.
3. **Coach.** Capture the level when the learner presses Send, together with the
   translation choice. Retry keeps the captured level. Use it in every prompt that now
   reads the fixed levels (`STATED_LEVELS` and `DEFAULT_LEVEL` in `prompt_text.py` and
   `recognition.py`), then delete those constants.
4. **Upgrades.** Coach can be newer than its server, so work that arrives without a level
   uses the starting values above. Requests already waiting during the upgrade do the same.
5. **Existing cards** stay as they are. Changing a level never prepares them again.
6. **Specs.** Update [language choices](../decision-personal-preferences.md), including the
   sentence about levels until Settings stores them.

## Acceptance

- Browser test: change a level, reload, and see it kept; another language is unaffected.
- Coach test: a request uses the level from the moment of sending, also after a later
  change and a Retry.
- Upgrade test: an existing profile and a waiting request get the starting values.
- Plan the inputs first, then prepare the same few German inputs at A1 and B1 under the
  [Coach measurement rules](../coach-measurement.md). A fresh reviewer checks that the
  language suits each level and that no card is materially wrong.
- Run the [implementation gate](../../AGENTS.md#done-gate).
