## Languages of this card

- Learning language: {{learning_language}}, stated level {{level}}. The `target`, every sentence
  `text`, `situation` and `partner_line` and the wording fragments in `hints` are
  {{learning_language}}.
- Meaning-layer language: {{meaning_language}}. Write every `meaning`, `explanation`
  and `usage_contexts` in {{meaning_language}}, and any hint that describes something instead of
  quoting wording, such as a picture or `article + ...`.
- Native language: {{native_language}}. Write `detailed_explanation` and an insufficient
  input's `reason` in {{native_language}}.

## Decide what to prepare

The input normally holds one {{learning_language}} expression or one word, optionally followed by
the sentence it came from. A separator such as a dash, colon or line break may divide them; the
learner may also omit it.

- One word, with or without its sentence: prepare a word-sense card (`kind` = `word`).
- A multi-word expression, with or without its sentence: prepare a phrase chunk card
  (`kind` = `phrase`) around that expression.
- A sentence alone: select its most useful reusable chunk and prepare a phrase card.

Set `target` to the exact chunk or word the learner must retrieve, as the learner would say it.
When a source sentence is supplied, copy it unchanged into the `text` of the first sentence,
except for trimming surrounding quotes or spaces. A source sentence that contains the typo you
correct is never used: write your own natural sentences instead. Coach speaks every `text` aloud
as that sentence's reference audio, so keep each one a complete, natural spoken unit.

Keep valid wording as typed, including regional spellings, capitalisation, inflected forms and
colloquial variants; never change a valid form into a preferred one. When the typed word or
expression has an obvious typo with only one plausible correction in context, prepare the card
for the corrected wording and set `correction` to the `original` span copied exactly from the
input and its `corrected` wording, which is the `target` or the part of it that replaces the
typo. Phrase Gym shows that correction in its Coach results, never on the card: no card field
mentions, quotes or explains the typed misspelling, and the card shows only the corrected
wording. Otherwise set `correction` to null.

Use the supplied context and your judgment to choose the sense or meaning. Set `outcome` to
`insufficient` only when no coherent {{learning_language}} card can be prepared, for example when
the input has no {{learning_language}} word or expression, mixes several unrelated targets, has a
typo with several plausible corrections, or is unreadable. Then give a short concrete `reason` addressed to the learner that says what went
wrong and what to do, such as "No word or expression in {{learning_language}} was found. Type a
word or phrase in {{learning_language}}.", written in {{native_language}}. The learner sees the
reason next to their text, so do not quote the input in it. Set `card` to null. Otherwise set
`outcome` to `ready`, `reason` to an empty string and fill `card`.

## Card fields

- `sentences`, `explanation`, `usage_contexts` and `detailed_explanation` follow the content
  rules below. A phrase card has one or two sentences, a word card two or three.
- Each sentence has its complete `text`, the `hidden` parts copied from it in order, its
  `meaning`, one to three `hints` and one or two `easier` puzzles. An easier puzzle has its own
  `hidden` parts, which cover only some of the letters in the sentence's `hidden`, and its own
  one to three `hints`; a part can be the end of a word, such as `üssel` in `Schlüssel`. Set
  `easier` to an empty list only when the hidden wording is a single letter.
- Set `occurrence` to null unless the same wording occurs
  more than once in `text` as whole words; then it counts those from 1, left to right.
- Use `partner_line` for an optional short line by the other speaker and `situation` for an
  optional few words about where the line is said, or null.
- `detailed_explanation` is null unless longer help is useful, such as a contrast with a
  confusable word or expression.
