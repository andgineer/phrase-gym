# Add your phrases

You can add phrases and words from your courses, notes or other learning material without
filling in individual phrase cards or handling any file.

## Type a phrase or word for Coach

Open the **Coach** tab and type a phrase or word, optionally followed by the sentence it came
from. Coach reads it in the language whose pages you are on, such as German at `#de/coach`. Pasted line breaks become spaces. For example, try
`take it with a grain of salt — I'd take his estimate with a grain of salt`. The sentence helps
Coach choose the right meaning; without it, Coach uses the most common useful one.

Choose a **Lesson**, then press **Send** or Enter. Coach remembers your lesson for each learning
language in this browser and chooses the newest available lesson when it cannot restore your choice.
To start a lesson, choose **Create new lesson…** and enter a **Lesson name**. If you have no lessons
in this language, enter the name directly.

Phrase Gym saves the text and its destination at once, even if [Coach is offline](installation.md#preparation-with-coach).
It clears the field and confirms the request. Coach later adds the card and its reference audio
to the lesson you chose when you sent it. A phrase becomes a card for its reusable chunk. A single
word becomes a card for one of its meanings. Your existing practice stays available while Coach works.

Every **Send** is prepared on its own with your current language choices and the lesson you
picked, even when you sent the same text before. If the finished card is exactly the same as one
already in your Library, Coach keeps the existing card with its schedule and recordings and
lists **Already in your Library** on the **Coach** page instead of adding a copy. A card that
differs in any cue, hint, explanation or example is added beside the first one with its own
schedule. To change a card, delete it and send the text again.

When Coach fixes an obvious typo, such as **definately → definitely**, the **Coach** page lists
the change. The card itself shows only the corrected wording, never your misspelling. A valid
variant, such as **colour**, keeps its form.

If Coach cannot use the text, for example because it is not in the language you are learning on
that page, cannot be read, could be several different words or is too long for one card, the
**Coach** page lists the text, its learning language and the reason in your native language.
Close it with **Dismiss**. Sending the text again asks Coach again.

If Phrase Gym's answer to **Send** does not arrive, the text stays in the field with the error
and **Retry sending**. It repeats that same send with the language choices and lesson it was sent
with, so Coach never prepares it twice. **Send** instead makes a new request with the current
choices. Once the card was deleted or the result dismissed, **Retry sending** reports that Phrase
Gym has no record of the send; press **Send** to send it again.

If a service problem stops Coach on every route your
[Coach provider](installation.md#coach-provider) allows, for example because no CLI is logged in
or each ran out of quota, Coach prints the reasons in its terminal, the **Coach** page offers
**Retry**, and the Practice page shows a notice below **Total**. Close the notice with **×** once you have read it.
**Retry** prepares that request again with the language choices and lesson it was sent with;
**Dismiss** on the **Coach** page gives it up. When the destination lesson was deleted,
**Choose another lesson…** fills in the original text so you can choose where to send it; sending
it replaces the failed request.

German cards follow German's row under **Settings** → **Languages**. With **Help in Russian**
(your native language) on, which is where German starts, a card asks in your native language for the German word or
phrase: its cue gives the meaning and its short help explains it in your native language, while
the answer, the example sentence and the reference audio stay German. A noun is practised with its article, such as
**die Tür**, and the help mentions gender and plural where useful. Capital letters count:
**essen** (to eat) and **das Essen** (food) are different words, and Coach keeps the one you typed.
English cards keep their English cues and short help; the longer explanation behind **More
explanation** is in your native language for every language. Coach downloads the German
reference voice with the first German card, as described in [Coach’s voices](piper-voice.md); if
that download fails, German text waits in the **Coach** page with **Retry** and the reason.

## Ask your personal AI agent

Pass [the agent instructions](https://andgineer.github.io/phrase-gym/agent-add-phrases/) to your AI agent; you do not need to read them.
Tell it where to find your material and give it your Phrase Gym server address. It prepares the
text, reuses suitable source recordings or generates missing audio, and submits the complete
material directly to Phrase Gym. Once the server confirms the import, the phrases are immediately
available for learning. Ask the agent to report what was added and any material it could not
finish.

The agent must be able to reach your server and prepare audio. If either is unavailable, resolve
that prerequisite with the agent before continuing.
