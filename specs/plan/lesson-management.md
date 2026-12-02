# Lesson selection and management

Let the learner choose the lesson when sending material to Coach and organize saved phrases in Library. Existing lessons and phrase memberships carry forward through the upgrade. [Data compatibility](../architecture.md#releases-and-data-compatibility)

## Coach destination

- Show a **Lesson** selector on Coach for the active learning language. Restore the last selected lesson ID from browser local storage for that language. On first use, or if that ID is unavailable, select the most recently created eligible lesson.
- Include **Create new lesson…** in the selector. When the language has no lessons, show **Lesson name** directly. Require a nonblank name for a new lesson. On **Send**, create it and save the queued request in one transaction, then remember the returned lesson ID. A lesson can be empty while preparation runs or after a rejection.
- Save the destination ID with each accepted request. Both full and basic cards publish to that destination even if the browser selection changes. Repeated submissions keep the existing duplicate behavior. Use the move command to relocate a phrase already in Library.
- Open Coach with the text prefilled from Library’s **Send to Coach** shortcut so the learner can see the destination before sending.
- Remove the fixed destination from Coach’s instructions. Phrase details display the lesson and any existing external source attribution. Omit Coach attribution for newly prepared and existing cards. [Current preparation flow](../decision-external-preparation-agent.md#coach-page-typed-phrases-and-words)

## Library controls

- Add **Move to another lesson…** to the phrase’s **…** menu. Offer other existing lessons for that phrase’s language. Update the existing phrase’s lesson membership in place, preserving its ID, schedule, audio, recordings and completed practice history. Refresh the Library list and open details so they reflect the move.
- Put **Delete lesson** in Library’s actions for the selected lesson. Delete an empty lesson immediately. For a lesson containing phrases, show a confirmation naming the lesson and the number of phrases. Explain that deletion removes those phrases and their saved recordings. Cancel leaves the lesson intact. For a lesson shared across languages, show counts by language in the confirmation.
- Check the lesson’s contents again in the deletion transaction. If the lesson has gained phrases since the learner requested or confirmed deletion, refresh the confirmation before deleting. Confirmed deletion uses the same history and file cleanup behavior as **Delete phrase** in the phrase’s **…** menu. After deletion, Library and Practice recover from a stale lesson filter. [Deletion and cleanup](../architecture.md#deletion-cleanup)

## Practice after deletion

Keep completed practice in the log when deleting a lesson or an individual phrase. The current streak, best streak, weekly target and completed practice totals still count that work. The saved recording count reflects recordings still available. [Practice facts](../decision-transfer-and-engagement.md#practice-entry-and-todays-facts)

**See today’s phrases** shows completions for phrases still in Library. Filter deleted phrases before paginating and refresh the list after either deletion path so already loaded rows disappear. Apply the filter to previously deleted phrases too. Update the practice facts decision to reflect the new list behavior when it ships.

## Implementation order

1. Make lesson availability explicit by language so empty lessons remain selectable. Backfill availability from existing phrases and keep stable lesson IDs and external import identities. Keep phrase source identity separate from lesson membership. Use the server’s creation order for the default.
2. Add server operations for creation, movement and deletion, then regenerate the client contract. Keep lesson creation and enqueueing atomic, and resolve the saved destination before atomic publication. Preserve the legacy destination for requests already queued when upgrading. If a selected lesson is deleted during preparation, surface the missing destination in Coach and let the learner retry with another lesson.
3. Wire the Coach selector and Library actions into the retained UI. Reconcile active practice and lesson choices after mutations while preserving completed history. Update the preparation, language and practice decisions and the user guides when the new behavior ships.

## Acceptance

- With no eligible lessons, create a named lesson from Coach and publish the phrase into it. With existing lessons, verify newest-by-creation default, explicit new lesson creation, per-language selection after reload and fallback after deletion. Switch destinations while work is queued and verify each card lands in the lesson selected on **Send**. Phrase details show no Coach attribution.
- Move a studied phrase through its **…** menu and verify its destination, existing schedule and saved recordings. Completed history retains its lesson snapshot. A phrase remains searchable and available to practice in its new lesson.
- In Library, delete an empty lesson without confirmation. For a nonempty lesson, verify cancellation and confirmed deletion, including a shared lesson and a lesson that receives a phrase while the confirmation is open. Verify a queued Coach request can recover if its destination is deleted.
- Rate a phrase, then delete it through **Delete phrase** or by deleting its lesson. Verify that **See today’s phrases** hides the deleted entries, including entries already loaded, and that the other rows still page correctly. Verify the current and best streaks still count the practice day even when every phrase studied that day has been deleted.
- Cover the server transactions and migration, including publication of already queued requests and continued external imports. Exercise the controls in both real-backend browser engines. Use the [repository gate](../../AGENTS.md#done-gate) when implementing this plan.
