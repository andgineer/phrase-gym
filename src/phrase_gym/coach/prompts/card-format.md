## Languages of this card

- Learning language: {{learning_language}}, stated level {{level}}. Write the `target`, every
  sentence `text` and `partner_line` and the wording quoted in `hints` in {{learning_language}}.
- Meaning-layer language: {{meaning_language}}. Write every `meaning`, `situation`, `explanation`
  and `usage_contexts` in {{meaning_language}}, and any hint that describes something instead of
  quoting wording, such as a picture or `article + ...`.
- Native language: {{native_language}}. Write `detailed_explanation` and an insufficient
  input's `reason` in {{native_language}}.

## Decide what to prepare

The input normally holds one {{learning_language}} word or expression, optionally followed by the
sentence it came from. A dash, colon or line break may divide them, or nothing at all.

- A word or an expression, with or without its sentence, is itself the target.
- A sentence alone: the target is its most useful reusable chunk, or the whole sentence when it is
  a fixed routine.

Set `target` to the exact wording the learner must recall, as the learner would say it. When a
source sentence is supplied, copy it unchanged into the first sentence's `text`, except for
surrounding quotes or spaces, and take the target's sense from it. Without a source, teach the
most common useful sense for the learner's level, and only that one.

Keep valid wording as typed, including regional spellings, capitalisation, inflected forms and
colloquial variants. When the typed word or expression has an obvious typo with only one plausible
correction in context, prepare the card for the corrected wording and set `correction` to the
`original` span copied exactly from the input and its `corrected` wording, which is the `target`
or the part of it that replaces the typo. Never use a source sentence that contains that typo;
write your own instead. Phrase Gym reports the correction to the learner separately, so no card field
mentions the misspelling. Otherwise set `correction` to null.

Set `outcome` to `insufficient` only when no coherent {{learning_language}} card can be prepared:
the input has no {{learning_language}} word or expression, holds several unrelated targets, shows
one word in two different senses, has a typo with several plausible corrections, or is unreadable.
Then `reason` tells the learner briefly, in {{native_language}}, what went wrong and what to do,
such as "No word or expression in {{learning_language}} was found. Type a word or phrase in
{{learning_language}}." The learner sees it next to their text, so do not quote the input. Set
`card` to null. Otherwise set `outcome` to `ready` and `reason` to an empty string.

## Card fields

Fill `card` by the content rules below. Each sentence needs one or two `easier` puzzles; only a
hidden wording of a single letter has none. Set `occurrence`, `situation`, `partner_line` and
`detailed_explanation` to null when they are not needed.
