# Reduce server calls

**Goal:** as few server calls as possible. A request only when something you do needs one. No polling, no update checks. iOS updates the app on its own schedule.

1. **Reveal: 1 request → 0.** The card arrives with its answer, and the grade reports that it was revealed. If the app is closed between reveal and grade, the card returns unrevealed.
2. **What stays:** one request per finished step, one per recording and one for the audio of each sentence not heard before. They protect your progress and your takes.
3. **Guard:** browser tests count requests for opening the app, switching tabs and languages, practising 5 cards and returning to the app. They fail if a count grows. Lower the guarded count of the 5 cards with item 1.

**Measured target:** five cards (three full examples, two puzzles) on Safari cost 10 requests today and 8 afterwards. Starting the app again after practising must stay free.

**Order:** item 1 changes the practice contract.

**Check:** repeat the same measurement afterwards, then full tests, independent review, GitHub checks. Deployment only with your approval.
