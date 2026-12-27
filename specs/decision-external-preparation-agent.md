# Material preparation and reference speech

## Externally prepared phrases

Course extraction, source login and source-specific tooling belong to the learner’s
external agent. The browser needs neither a package editor nor a file picker. The agent
delivers text and complete reference audio together through the [HTTP API](development.md#http-api)
for immediate publication. Raw words and sentences go through the
[Coach request flow](#coach-page-typed-phrases-and-words).

The generated contract defines the UTF-8 JSON envelope. Keep the [agent guide](../docs/common/agent-add-phrases.md#schema)
in sync when the contract changes. Each source item belongs to a lesson. A submission
can cover several lessons. Source links are opaque attribution.

Coach and external authors follow the [same content rules](decision-targeted-drilling.md).
A prepared item contains its objective and one or more complete sentence cards. Each
card supplies its own text, target spans, puzzles, hints and matching audio. Preserve
source coverage and attribution. Keep raw input, bare URLs and dialogue scripts out
of complete imports. Distinguish blind answerability and language review from package
validation and technical audio checks.

When several collections contain the same expression, each keeps its own card and
schedule. Existing course sentences keep their text and recording.

Validate the whole submission before adding it. The preparation agent corrects validation errors and retries; unresolved failures retain the concrete error through the existing failure path. Identical input-ID/content retries return the same result; changed content under that ID asks for a new input ID. A new submission containing the same source/item identity must not silently duplicate or overwrite a learned phrase: show the conflict and permit a new phrase after the learner confirms deletion of the old one. No semantic deduplication service is required.

## Reference speech

Coach sends each sentence’s complete revealed wording to a local voice separately. Prefer Qwen for the current catalog's supported codec languages: English, German, Spanish, French, Italian, Korean, Portuguese, Russian and Chinese. Apple silicon macOS 14+ with native Python 3.13 is the supported Qwen host boundary. Automatic routing uses Piper where Qwen cannot run or does not support the language; a Qwen setup or synthesis failure on a supported host is retryable and never silently changes to Piper. Settings chooses the English voice only: the deliberate Piper override stays available, and the Settings API can require Qwen for English even on an unsupported host (where it fails clearly). Non-English routing ignores that English choice. Serbian uses the accepted StyleTTS2 `businessman` preset on supported Macs and Piper elsewhere. No additional catalog languages or models are implied.

The pinned Qwen model supplies native Vivian for Chinese and Sohee for Korean. Aiden remains English's conversational preset and is the learner's audibly compared choice for German over Piper Thorsten and Ryan. The same multilingual Aiden preset serves Spanish, French, Italian, Portuguese and Russian, which have no native preset in this model; this selection does not establish attended speech quality. Each request names its codec language explicitly and separates transcript from language-appropriate delivery. German uses the audition's neutral Standard German instruction at conversational pace; it never receives the American English instruction. The [profiles](../src/phrase_gym/coach/qwen_profiles.py) define the precise delivery instructions.

Coach captures the English backend choice at claim time and prepares once per attempt. An unavailable voice is detected in preflight before card preparation. A synthesis failure publishes nothing and requires explicit retry of the same request. Practice plays the saved reference; changed routing applies only to new references.

The learner rejected Serbian Piper for misplaced stress and an affricate-like `t` in
`vidimo se sutra`, and accepted the male StyleTTS2 audition. Keep Piper on other platforms
until their dependency artifacts and real synthesis are verified.

The [speech runtime constraints](coach-speech.md) cover model storage, provisioning,
synthesis bounds, delivery and the Piper catalog. The [voice guide](../docs/src/en/piper-voice.md)
covers downloads and recovery for learners.

### External reference audio

The [agent audio procedure](../docs/common/agent-add-phrases.md#audio-preparation)
owns reuse, conversion and synthesis instructions. Preserve the source’s association
between each complete example and its recording. Only an explicit learner request
authorizes content edits, always on a copy. Missing audio can come from an authorized
external voice. Phrase Gym accepts finished references and never fetches remote audio URLs.

Technical validation covers format, decoding and request size. It cannot establish
pronunciation or learner preference. Routine imports need no listening, transcription,
ASR or semantic audio review. Attended listening can be requested separately. Automated
tests remain silent.

## Coach page: typed phrases and words

The [learner workflow](../docs/src/en/importing-phrases.md#type-a-phrase-or-word-for-coach)
has one submission point. Both matching and empty Library searches can prefill Coach with
the trimmed query. Opening the form never queues work. Keep the learning language on
navigation and preserve the [current practice view](decision-core-trainer.md#current-views-and-retries)
and its recordings. Material from echo-words uses this flow or an external package.
Its source remains read-only.

Normalise pasted line breaks to spaces. Remember the last eligible lesson per browser
and learning language, falling back to the newest. Require a nonblank lesson name for
a new destination and show the name field directly when no lesson exists. Create the
lesson and request atomically. The empty lesson remains selectable even after rejection.

Bind publication of both basic and complete cards to the destination at send time.
Later browser choices cannot redirect pending work. A deleted destination requires
explicit resubmission through the [Coach results](#results-in-coach) flow.

### Input decisions

Capture the learning language when the learner presses Send, including for a draft from Library. Coach judges the text in that language. The meaning layer follows [the learner's translation choice](decision-personal-preferences.md), and detailed help uses the native language. Every learning language applies it.

| Submitted text | Coach outcome |
|---|---|
| Valid word or expression, including a regional spelling or inflected form | Preserve the wording. Use the source to identify the intended expression and any sense it establishes. A valid word alone can be practised for its form. |
| Obvious typo with only one plausible correction in the available context | Use the corrected form automatically. Show the learner the change, for example **definately → definitely**, in the Coach result only. The card shows only the corrected wording: no card text, explanation or help mentions the misspelling, so practice never rehearses the error. |
| Wrong language, unintelligible text or several plausible corrections | Reject the input and keep it out of practice. A plausible guess is insufficient to change what the learner studies. |

A valid form with several meanings can support wording practice. Claim a particular meaning only when the available evidence supports it. A valid variant needs no correction to a preferred dialect. Coach never asks the learner to select a meaning, approve a correction or review a card before publication.

### Results in Coach

Every deliberate **Send** reports **Saved for Coach** once accepted. Each submission captures its own wording, selected lesson and [current language choices](decision-personal-preferences.md). Prepare it even if the same input is waiting, was rejected or already produced a card. Never look up past requests by text to decide whether to prepare it.

At publication compare complete learning items in the same language. Include the
objective, sense, ordered sentence texts, spans, puzzles, hints, instructions, usage and
explanations. Ignore lesson, identifiers, audio and practice state. On an exact match,
report **Already in your Library** and keep all existing content and progress intact.
Group examples of the same objective within a preparation result under one schedule.
Distinct submissions remain separate items unless identical. Do not merge on spelling
alone or silently rewrite an existing schedule.

- A correction notice shows the original and corrected wording. A rejection notice gives the submitted text, learning language and reason. **Dismiss** removes a notice across devices. Removing a card also clears any notices tied to it.
- A service failure leaves the request unfinished. **Retry** resumes that request with its original language choices and lesson and clears its failure notice. **Choose another lesson…** lets the learner replace a missing destination. Dismissing a failure in Coach discards the unfinished request. Closing the notice in Practice alone leaves the Coach retry available.

The inbox uses [active requests and temporary notices](architecture.md#coach-request-lifetime). Coach logs service failures, and Practice shows a dismissible notice below cumulative work with the practice facts already loaded. The browser reads inbox results when Coach opens, returns to view or **Sync** is pressed, re-asking the service only while Coach work is unfinished or its [stored read](decision-online-only.md#stored-reads-and-sync) is no longer current. There is no progress polling or live job dashboard.

### Coach prompts and evaluation

Coach automatically prepares the safest useful card permitted by the [content decision](decision-targeted-drilling.md#basic-wording-practice). Coach prompts and the external-agent guide use the same files of authoring rules for enriched content: language-neutral rules that speak of the learning, meaning-layer and native languages, plus a section for each language that needs its own notes. German notes cover nouns practised with their article, capitalisation as part of the word (**essen** and **das Essen** are both valid and never corrected into each other, while a lowercase noun after an article is an obvious typo) and separable verbs, whose parts can be marked in separate spans. Keep language judgments in vendor-neutral prompts and mechanical contract checks in code. Adapters own structured result delivery and bounded execution under the [provider and CLI policy](architecture.md#coach-provider-selection). A malformed response cannot authorize publication.

### Preparation by provider

Card quality on the paid routes comes from strong models. Weaker, cheaper models cannot produce quality cards, so token savings must come from how Coach calls the strong models, never from switching models.

| Route | Preparation |
|---|---|
| OpenAI subscription | `gpt-6.1-sol` at medium effort prepares the card. Separate calls on the same model answer its fronts blind, review it and revise it, for at most two rounds. A card the mechanical checks still refuse gets one more call to repair exactly that. |
| Anthropic subscription | `claude-opus-5-5` at medium effort, in the same flow. |
| Gemini free | One recognition call with `gemini-4-hydrogen-low` under the Antigravity routing policy. The program builds [basic wording practice](decision-targeted-drilling.md#basic-wording-practice) from the confirmed text. |
| Gemini subscription | Preparation design remains open until measured on that subscription. |

The paid routes keep this flow until a token-saving change passes measurement on the same held-out inputs with fresh blind semantic review: no fewer complete cards, no lower cue quality and no materially wrong result. A change that lowers card quality is rejected whatever it saves. Most of each paid call is CLI overhead, not Coach content, which is where savings are sought first.

On subscription routes every front is answered blind before the card is reviewed. The reader receives only the fronts, the language, the level and the meaning language: no target, answer, explanation or learner input. Full recall and the easier puzzles go to two separate reading calls that run at the same time, because an easier front shows part of the full answer; in a trial on saved cards, **ausgehen** came up as a second answer for **aussteigen** only when the easier fronts were withheld. The easier fronts are blind to the full answer but not to each other: within their one call, a neighbour can show the words that another front hides, as it did for 38 of 109 easier fronts in the paired measurement. A weak clue in such a front can pass unnoticed there. A third call for them is not worth its cost, because the review judges those clues as well. The review receives each front with the expected answer, the reader's answer and whatever else the reader found possible. That is how a second common answer or a misleading hint comes to light. After a revision only the changed fronts are read again. A failed reading is a service failure like any other step. The review also checks the original submission, its learning language, target, correction, source sentence and every addition against the shared content rules, and the revision corrects what it finds. The reviewer judges which expressions the card contrasts and whether hints point to the target; mechanical checks do not infer a competing expression from bold formatting. A mechanical refusal must be certain, and a sentence it refuses never hides what the other sentences still need. A card that still fails the mechanical checks after its repair is not published. A repaired card, or one corrected in the second round, gets the mechanical checks but no further language review; that limit is accepted, because the last correction is small and another round costs every learner more waiting. An unavailable or interrupted review or revision is a service failure, and its incomplete draft is discarded. Every published exercise requires validation, matching audio and atomic publication.

Gemini free accepts lower card quality: a gap in the learner's own sentence or a partial form of the wording, without meaning cues or examples. Only language correctness is required there: keep valid input, correct only an obvious typo and reject wrong-language or unintelligible text. In the text-only proof of concept the free-route verifier accepted both a misleading synonym and a gloss that reversed the action in its sentence; the wording-only exercise avoids those errors.

**Evidence.** Branch `coach-plan-trial` on origin implements the cheaper alternative: `claude-haiku-5-5` writes and `claude-sonnet-5` checks, or `gpt-5.6-luna` writes and `gpt-5.6-terra` checks, all at low effort. On 12 held-out English inputs per route, judged blind by a fresh reviewer on 2026-11-25, the strong flow produced 10 full cards out of 12 on each route, with average cue quality 4.8 on Claude and 4.2 on Codex and no material error. The cheaper pairs produced 2 and 0 full cards, average cue quality 2.6 on both, and the Claude pair failed to correct **thier** to **their**. The weaker writers under-delivered: luna returned no examples, and haiku often returned too few hints for one justified checker rejection to leave a full card. Most of their cards fell back to letter skeletons such as **co…** for **colour**, which the reviewer judged unusable. They also missed the token goal, using 89.5% of the strong flow's tokens on Claude and 80% on Codex. Claude's list price fell to about 26%, but only because the models are cheaper, which does not justify the quality loss.

## Repair and scope

A bad phrase is fixed by confirmed deletion and a corrected submission through Coach or the external agent. An internal **Recreate** action can follow the Coach page path later if useful; it is not a prerequisite for studying a course batch. The [plan](plan/implementation-plan.md) owns ordering and acceptance. The generic Phrase Gym request API is the entry point; course extraction plugins, direct source integration, source mutation and native desktop UI are not hidden prerequisites.
