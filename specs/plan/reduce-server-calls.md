# Reduce server calls

**Goal:** as few server calls as possible. A request only when something you do needs one. No polling, no update checks. iOS updates the app on its own schedule.

1. **Audio: up to 4 requests per reveal → 1.** Download a sentence's audio once and keep it on the device. Replay, Compare and later returns of the same sentence use that copy.
2. **Lesson and phrase lists: 10 requests for 8 tab switches → at most 1 per language.** Keep each language's list on the device. Switching tabs, languages or apps never reloads it.
3. **Grading no longer throws the lists away.** Today every grade marks them as outdated. Update today's counts from the answer to the grade itself.
4. **Languages, settings and lists lose their 24-hour expiry.** They stay until you change something or press Sync.
5. **Changes made elsewhere are noticed for free.** Every answer the server already sends carries a small "library changed" mark and the app version. Only a changed mark reloads a list, when you next open it.
6. **File-cleanup status: on every Library opening → only after you delete something.**
7. **Reveal: 1 request → 0.** The card arrives with its answer, and the grade reports that it was revealed. If the app is closed between reveal and grade, the card returns unrevealed.
8. **What stays:** one request per finished step and one per recording. They protect your progress and your takes.
9. **Guard:** browser tests count requests for opening the app, switching tabs, practising 5 cards and returning to the app. They fail if a count grows.

**Order:** 1, 2 and 6 first (pure waste, low risk), then 3–5, then 7, which changes the practice contract. The guard grows with each step.

**Check:** the full request list being made now supplies the "before" counts. After each step: full tests, independent review, GitHub checks. Deployment only with your approval.
