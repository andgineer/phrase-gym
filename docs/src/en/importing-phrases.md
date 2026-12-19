# Add phrases and lessons

Use **Coach** for a word or expression. For a whole lesson with its original recordings,
[ask your AI agent](#ask-your-personal-ai-agent). Check your [language and help choices](settings.md#languages)
before you start.

## Type a phrase or word for Coach

1. Open **Coach** and select the language of your material. For Serbian, you can type
   in either Latin or Cyrillic script.
2. In **Phrase or word**, type the expression. Add the sentence you heard it in to help
   Coach pick the right meaning. For example, try
   `take it with a grain of salt — I'd take his estimate with a grain of salt.`
   Pasted line breaks become spaces.
3. Pick a **Lesson** or choose **Create new lesson…**. If this is your first lesson
   in that language, type the **Lesson name** directly.
4. Press **Send** or Enter. **Saved for Coach** confirms that Phrase Gym has your text.
   You can keep practising while you wait.

For German words, keep the capitalisation. **essen** means “to eat” and **das Essen** means
“food”. [Your provider](coach.md#coach-provider) determines how much help a card includes.

Your browser remembers the last lesson you used in each language. If that lesson is gone,
it selects the newest available one. Check the destination before sending.

[Coach](coach.md) adds the card and its example audio to the lesson you chose, even if
you switch languages while it works. If Coach is off, the request waits until you start it.
Check [Library](library.md) for the new card. Press **Sync** to refresh the page.

## Check a Coach result

| Message or action | What to do |
|---|---|
| **Corrected and added to Library** | Review the change, such as **definately → definitely**. The card uses only the corrected form. Valid variants like **colour** keep their spelling. |
| **Already in your Library** | Find the existing card in Library. It keeps its lesson, schedule and recordings. |
| **Not added** | Read the reason. Check the selected language, shorten the text or add context, then send it again. |
| **Coach could not finish** | Check [Coach setup](coach.md#if-a-card-is-missing) or [voice downloads](piper-voice.md#if-a-voice-fails), then press **Retry** to keep the original lesson and language choices. |
| **Choose another lesson…** | The original lesson was deleted. Choose another destination and send the same text to replace the failed request. |

**Dismiss** clears a notice across devices. Dismissing a failed request also abandons it.
Closing a warning on **Practice** with **×** leaves the request available in Coach.

If you didn’t get a confirmation and the text is still in the field, use **Retry sending**.
It repeats the original request safely. If Phrase Gym no longer has a record of it, use
**Send** to make a new request.

Each deliberate **Send** asks Coach to prepare the text again. It keeps an existing card
when the study content matches exactly. Different examples, hints or explanations can
produce a separate card with its own schedule. To replace an incorrect card,
[delete it](library.md#delete-a-phrase-or-lesson) and send the corrected material.

## Ask your personal AI agent

Give your agent the [import instructions](agent-add-phrases.md), the location of the
lesson and your Phrase Gym address. It needs access to both the source material and the
running server. The default address works for an agent running on the same computer.

You can copy this request and replace the lesson name and location.

```text
Follow https://andgineer.github.io/phrase-gym/agent-add-phrases/
to add Lesson 3 from my course folder to http://127.0.0.1:8000.
Keep the originals unchanged and reuse the recordings.
Tell me what you added and which phrases you couldn’t finish.
```

Your agent can generate missing audio with a suitable voice. Ask for a sample before
a large import if you’d like to hear the voice first. It can choose a different voice
from the one in your Coach settings. If it can’t generate missing audio, it can send
that text to Coach instead. Tell it which lesson to use or what to call a new one.

After the agent confirms the import, press **Sync**, select the language in **Library**
or **Practice** and choose the lesson. If the language is missing, [add or show it](settings.md#languages).
