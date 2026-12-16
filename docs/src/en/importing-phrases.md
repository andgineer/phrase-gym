# Add your phrases

You can add phrases and words from your courses, notes or other learning material without
filling in individual phrase cards or handling any file.

## Type a phrase or word for Coach

Open the **Coach** tab and select the language of your material above it. If the language is
missing, open **Settings** → **Languages** and use **Add language** or **Show**. For example,
select **Serbian** to send Serbian text, whether it is written in Latin or Cyrillic script.
Type a phrase or word, optionally followed by the sentence it came from. Pasted line breaks become
spaces. For English, try
`take it with a grain of salt — I'd take his estimate with a grain of salt`. The sentence helps
Coach choose the right meaning; without it, Coach uses the most common useful one.

Choose a **Lesson** available in the selected language, then press **Send** or Enter. Coach
remembers your lesson for each learning language in this browser and chooses the newest
available lesson when it cannot restore your choice.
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

### Choose the language of help and speech

In **Settings** → **Languages**, **I speak** sets your native language. Each learning language
has its own **Help in …** choice when it differs from your native language. For new cards, turn
it on to get cue glosses and short help in your native language, or off to keep them in the
language you are learning. For example, with **I speak** set to English, turning **Help in
English** on for Serbian gives English glosses and short help. Turning it off gives Serbian
glosses and short help. In both cases, the answer, example and reference audio are Serbian.
**More explanation**, when available, uses your native language. Existing cards keep their help
when you change these choices.

In a full German card, practise a noun with its article, such as **die Tür**. The help can cover
gender and plural. Capitalization can distinguish words such as **essen** (to eat) and **das
Essen** (food).

The **English reference voice** in **Settings** → **Coach** selects Qwen or Piper for English.
Other learning languages choose automatically: Qwen where the model and host support them,
Serbian StyleTTS2 on supported Macs, and Piper elsewhere. A Qwen failure on a supported host
shows **Retry** without substituting Piper. First use provisions the selected voice locally.
[Coach’s voices](piper-voice.md) describes the defaults and how to configure another
Piper voice locally.

## Ask your personal AI agent

Pass [the agent instructions](https://andgineer.github.io/phrase-gym/agent-add-phrases/) to your AI agent; you do not need to read them.
Tell it where to find your material, which course lesson to prepare and your Phrase Gym server
address. Set your language and help preferences before it starts. The agent reads your saved
choices, prepares the text, reuses suitable source recordings or generates missing audio in
the language you're learning, and submits the complete lessons. Once the server confirms the
import, select that language in **Library** or **Practice** and choose the lesson. If the language
is missing from the tabs, add or show it in **Settings** → **Languages**. Ask the agent to report
what was added and any material it could not finish.

The agent needs access to your server and a suitable recording or voice for each phrase. If
it can reach Phrase Gym but lacks a suitable voice for text without recordings, it can send
that text to Coach for local preparation. Tell it which existing lesson in that language to
use or what to call the new one. For a complete import, the agent supplies the audio and can
choose a suitable voice independently of the English Coach setting. If you want to hear a new
voice before a large import, ask the agent for a sample.
