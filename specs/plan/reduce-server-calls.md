# Reduce server calls

**Goal:** as few server calls as possible. A request only when something you do needs one. No polling, no update checks. iOS updates the app on its own schedule.

1. **Audio: up to 4 requests per reveal → 1, then none for a sentence already heard.** Download a sentence's audio once and keep it on the device. Replay, Compare and later returns of the same sentence use that copy.
2. **Lesson and phrase lists: 10 requests for 8 tab switches → at most 1 per language.** Keep each language's list on the device. Switching tabs, languages or apps never reloads it.
3. **Grading no longer throws the lists away.** Today every grade marks them as outdated. Update today's counts from the answer to the grade itself.
4. **Languages, settings and lists lose their 24-hour expiry.** They stay until you change something or press Sync.
5. **Changes made elsewhere are noticed for free.** Every answer the server already sends carries a small "library changed" mark and the app version. Only a changed mark reloads a list, when you next open it.
6. **File-cleanup status: on every app start → only after you delete something.**
7. **Reveal: 1 request → 0.** The card arrives with its answer, and the grade reports that it was revealed. If the app is closed between reveal and grade, the card returns unrevealed.
8. **Start: 2 requests → 1.** Today it also reloads the counts of the page it is leaving.
9. **What stays:** one request per finished step and one per recording. They protect your progress and your takes.
10. **Guard:** browser tests count requests for opening the app, switching tabs, practising 5 cards and returning to the app. They fail if a count grows.

**Measured target:** five cards (three full examples, two puzzles) on Safari cost 13 requests today and 8 afterwards. Starting the app again costs 2 data requests today and none afterwards. Seven language switches cost 11 on Practice and 14 in Library today; afterwards only the first visit to a language costs anything.

**Also fix:** after a rollback the server can tell a browser that its newer page is still current. Compare the page by content only. This adds no request.

**Order:** 1, 2, 6 and 8 first (pure waste, low risk) together with the rollback fix, then 3–5, then 7, which changes the practice contract. The guard grows with each step.

**Check:** repeat the same measurement after each step, then full tests, independent review, GitHub checks. Deployment only with your approval.
