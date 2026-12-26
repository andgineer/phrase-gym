# Language choices

Keep a small Settings page in Vue. The learner can read and change the native language, the [learning languages](#separate-learning-languages) with the translation choice of each, learning timezone, the daily due and new phrase limits, [how often phrases come back](decision-core-trainer.md#scheduling-choices) and the [weekly target](decision-transfer-and-engagement.md#weekly-target); no external agent or profile API is required to edit them. Stated proficiency and a short preparation note are optional context. Every choice applies as soon as it is made, with no Save button: a learner who must remember to save loses changes. A typed value applies when the learner leaves its field, so an unfinished entry such as a half-typed timezone is never sent. A refused value stays in its field and the reason stays in view until it is corrected. Navigation never changes these choices. The daily limits start at 20 due and five new phrases. Daily and Extra read their current values for allowance decisions; an increase can make more work available today. Each limit is a nonnegative integer, and both cannot be zero.

Settings also stores the learner’s [Coach provider selection](architecture.md#coach-provider-selection), which applies across learning languages.

The learner's current choices are:

| Learning language | Stated proficiency | Translation in native language |
|---|---|---|
| English | B2+ | Off |
| German | A1 | On |
| Serbian | Not stated | Off |

Until Settings stores proficiency, Coach uses these stated levels, English B2+ and German A1, and A1 for any language without a stated level. A newly added language starts with translation on, except Serbian, which follows this learner's choice above. The native language applies to the whole profile; this learner's is Russian. The learning timezone is Europe/Belgrade. These are this learner's initial values, not universal defaults.


Each card has a meaning layer: the short meaning of each sentence's hidden wording, any words that describe the situation or a picture, and the short help shown during study and after reveal. What the other speaker says stays in the learning language. With **Translation in native language** on, the meaning layer is in the native language. With it off, the meaning layer is in the learning language itself. The optional detailed explanation always uses the native language and appears only on request. A beginner needs translations they understand, while an advanced learner stays inside the language. Coach's own instructions and inbox reasons use the native language. Neither answer-bearing layer is shown before an independent response. A detailed explanation and a proficiency questionnaire are not requirements for every MVP card.

Imported batches declare their learning language and meaning-layer language and must match the selected choices; mismatch reports what to change instead of silently translating. Coach snapshots the learning language, native language and translation choice at submission. The learning language determines whether the submitted form is valid. A German source remains German when its meaning layer is Russian. Changing Settings affects subsequent preparation, not existing cards or saved recording snapshots. Existing content can be replaced explicitly; no revision registry or automatic mass re-preparation is required.

Keep existing independent device/audio preferences where useful. UI language follows the native or current learning language as already supported by Vue; no new localization project is needed for the first English content path.

[Research on translation and explanations](research/words-in-context.md#translation-or-l2-explanation) does not prove that advanced learners should avoid their native language. Comprehensibility and this learner's choices govern these settings. No source establishes a precise proficiency cutoff for switching prompt language.

## Separate learning languages

Each learning language is studied separately. Daily, Extra, Library and phrase-specific Practice show only the selected language's cards, and each language has its own daily due and new allowance under the same configured limits. A lesson keeps its language eligibility after its last phrase moves or is deleted. A learner-created lesson starts in its creation language. An external course lesson can belong to several languages when imports use the same source and lesson identities. The streak, the weekly target and **Progress** include practice in any language.

A language line sits above the content of Practice, Library and Coach, including an open card. It holds one button per shown learning language, with the selected one highlighted. Pressing a button keeps the current tab and opens it in that language; leaving an open card this way is the same as leaving it through a tab. Settings apply to the whole profile, so the Settings tab shows no line: there a language button would change nothing visible and only silently decide the language the other tabs open in. Returning from Settings keeps the language in use. Each language's pages have their own bookmarkable address, so a bookmark opens practice in that language directly. An address that names no shown language, including a hidden one, opens the first shown language. Sends from Coach and from a Library search capture the language of the page in use.

The **Languages** panel in Settings manages the learning languages next to the native language, without a limit on their number. Managing languages is an occasional choice, so it lives with the other choices rather than on every tab. The panel lists the shown languages in line order, then hidden languages that keep phrases, lessons or waiting Coach requests. Each row holds that language's translation choice, labelled with the native language as help in that language, so a language and its choices sit together; a learning language equal to the native language has no such choice.

Any language Coach can voice can be learned. Coach's preparation rules are language-neutral, so the only per-language requirement is a reference voice: the catalog is every language with a [Piper voice that Coach's runtime can speak](decision-external-preparation-agent.md#reference-speech). A language without one is not offered, because a card without a reference loses its pronunciation model and comparison.

- **Add language** chooses a language from the rest of the catalog and adds it at the end of the line.
- **Hide** removes the button only. The language's phrases, lessons, schedule and Coach results stay intact, and **Show** restores everything. Hiding the language in use makes the first shown language the one in use. Choosing another lesson for a Coach result in a language that is not shown puts that language back on the line.
- **Delete** is allowed only for a language without phrases and without Coach requests still waiting, whose lessons Coach would otherwise lose, after a confirmation. It removes the language's empty lessons, its eligibility in lessons shared with other languages and its per-language practice state; completed practice facts remain in the streak, weekly target and Progress. The language then leaves the list and can be added again.

At least one language stays shown. The shown languages and their order are stored with the learner's other choices, so every device shows the same line. A profile that never chose shows English and German. The line is designed for up to four languages, which fit a phone screen without scrolling; with more, the language buttons scroll sideways.
