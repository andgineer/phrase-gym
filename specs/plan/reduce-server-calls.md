# Reduce server calls

**Goal:** as few server calls as possible. A request only when something you do needs one. No polling, no update checks. iOS updates the app on its own schedule.

1. **Grading no longer throws the lists away.** Today every grade marks them as outdated. Update today's counts from the answer to the grade itself.
2. **Languages, settings and lists lose their 24-hour expiry.** They stay until you change something or press Sync.
3. **Changes made elsewhere are noticed for free.** Every answer the server already sends carries a small "library changed" mark and the app version. Only a changed mark reloads a list, when you next open it.
4. **Reveal: 1 request → 0.** The card arrives with its answer, and the grade reports that it was revealed. If the app is closed between reveal and grade, the card returns unrevealed.
5. **What stays:** one request per finished step, one per recording and one for the audio of each sentence not heard before. They protect your progress and your takes.
6. **Guard:** browser tests count requests for opening the app, switching tabs and languages, practising 5 cards and returning to the app. They fail if a count grows. Lower the guarded counts with each item.

**Measured target:** five cards (three full examples, two puzzles) on Safari cost 10 requests today and 8 afterwards. Starting the app again after practising costs 3 data requests today and none afterwards.

**Order:** 1–3 first, then 4, which changes the practice contract.

**Check:** repeat the same measurement after each step, then full tests, independent review, GitHub checks. Deployment only with your approval.
