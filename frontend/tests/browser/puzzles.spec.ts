import type { Page } from '@playwright/test'
import { card } from './extra-package'
import { installFakeMedia } from './fake-media'
import { expect, test } from './fixtures'
import { continueStep, moveServerClock, publishPackage } from './helpers'

// Every puzzle comes from the stored card, so all of this works without Coach.
test.use({ coachEnabled: false })
test.beforeEach(async ({ page }) => installFakeMedia(page))

type Puzzle = { hidden: string[]; hints: string[] }
type Line = Puzzle & { target: string; text: string; meaning: string; easier: Puzzle[] }

const authored = ({ hidden, hints }: Puzzle) => ({
  hidden: hidden.map((text) => ({ text })),
  hints,
})

const puzzlePackage = (line: Line, language = 'en', meaningLanguage = 'en') => ({
  format: 'phrase-gym.package',
  version: 4,
  package_id: 'puzzles-v1',
  source_id: 'puzzles-source',
  source_label: 'Puzzle course',
  learning_language: language,
  meaning_language: meaningLanguage,
  lessons: [
    {
      lesson_id: 'puzzles',
      title: 'Puzzles',
      phrases: [
        {
          item_id: 'puzzle',
          target: line.target,
          explanation: `**${line.target}** is the expression to recall.`,
          sentences: [
            {
              sentence_id: 's1',
              text: line.text,
              meaning: line.meaning,
              ...authored(line),
              easier: line.easier.map(authored),
            },
          ],
          usage_contexts: ['everyday talk'],
        },
      ],
    },
  ],
})

const prompt = (page: Page) => card(page).locator('.practice-prompt')
const hint = (page: Page) => card(page).locator('.hint')
const answer = (page: Page) => page.getByTestId('practice-phrase')
const start = (page: Page) => page.getByRole('button', { name: 'Start', exact: true })

async function expectPuzzle(page: Page, line: Line, front: string, clue: string) {
  await expect(prompt(page)).toHaveText(front)
  await expect(card(page).locator('.prompt-meaning')).toHaveText(line.meaning)
  await expect(hint(page)).toHaveText(`Hint: ${clue}`)
  await expect(card(page).getByRole('button', { name: 'Hint' })).toHaveCount(0)
  await expect(card(page).locator('.practice-instruction')).toHaveCount(0)
  await expect(answer(page)).toHaveCount(0)
  await expect(card(page)).not.toContainText(line.text)
}

const gardens = 'picture sitting between two gardens'
const examples: { line: Line; easier: string; full: string; clue: string; language?: string }[] = [
  {
    line: {
      target: 'der Schlüssel',
      text: 'Wo ist der Schlüssel?',
      meaning: 'Где ключ?',
      hidden: ['der Schlüssel'],
      hints: ['артикль + Sch…'],
      easier: [{ hidden: ['der', 'üssel'], hints: ['артикль + Sch…'] }],
    },
    easier: 'Wo ist ___ Schl_____?',
    full: 'Wo ist __________?',
    clue: 'артикль + Sch…',
    language: 'de',
  },
  {
    line: {
      target: 'neither … nor',
      text: 'She speaks neither French nor Italian.',
      meaning: "She doesn't speak either language",
      hidden: ['neither', 'nor'],
      hints: ['n… / n…'],
      easier: [{ hidden: ['nor'], hints: ['n… / n…'] }],
    },
    easier: 'She speaks neither French __________ Italian.',
    full: 'She speaks __________ French __________ Italian.',
    clue: 'n… / n…',
  },
  {
    line: {
      target: 'on the fence',
      text: "I'm still on the fence about moving.",
      meaning: 'Undecided',
      hidden: ['on the fence'],
      hints: [gardens],
      easier: [{ hidden: ['fence'], hints: [gardens] }],
    },
    easier: "I'm still on the __________ about moving.",
    full: "I'm still __________ about moving.",
    clue: gardens,
  },
]

for (const { line, easier, full, clue, language = 'en' } of examples)
  test(`${line.target} is rebuilt from an easier puzzle before its full recall`, async ({
    page,
  }) => {
    const meaningLanguage = language === 'de' ? 'ru' : 'en'
    await publishPackage(page, puzzlePackage(line, language, meaningLanguage), 1, { unmet: true })
    await page.goto(`/#${language}`)
    await start(page).click()
    await expect(answer(page)).toHaveText(line.text)
    await expect(answer(page).locator('mark')).toHaveText(line.hidden)
    await continueStep(page)
    await expectPuzzle(page, line, easier, clue)
    await page.reload()
    await start(page).click()
    await expectPuzzle(page, line, easier, clue)
    await continueStep(page)
    // The first recall and the next visit after success hide the same whole target.
    for (let visit = 0; visit < 2; visit++) {
      await expectPuzzle(page, line, full, clue)
      await page.reload()
      await start(page).click()
      await expectPuzzle(page, line, full, clue)
      await card(page).getByRole('button', { name: 'Reveal', exact: true }).click()
      await expect(answer(page)).toHaveText(line.text)
      await expect(card(page)).toContainText(`${line.target} is the expression to recall.`)
      await card(page).getByRole('button', { name: 'Good', exact: true }).click()
      await expect(page.getByTestId('lesson-counts')).toContainText('Nothing waiting today')
      await moveServerClock(page, new Date(Date.now() + 40 * 24 * 3600 * 1000).toISOString())
      await page.reload()
      if (!visit) await start(page).click()
    }
  })

const granted: Line = {
  target: 'take it for granted',
  text: "Don't take it for granted.",
  meaning: 'Remember how much it is worth',
  hidden: ['take it for granted'],
  hints: ['t… · gr…', 'four words', 'a gift nobody thanks for'],
  easier: [
    { hidden: ['it', 'for'], hints: ['Two short words', 'i… · f…'] },
    { hidden: ['take', 'granted'], hints: ['t… · gr…', 'a gift nobody thanks for'] },
    { hidden: ['granted'], hints: ['gr…', 'a gift nobody thanks for'] },
  ],
}

test('a varied puzzle and its hint stay through reloads and change on the next visit', async ({
  page,
}) => {
  await publishPackage(page, puzzlePackage(granted), 1, { unmet: true })
  await page.goto('/')
  await expect(page.getByTestId('lesson-counts')).toHaveText('0 due · 1 new')
  await start(page).click()
  await continueStep(page)
  await page.reload()
  const seen: { front: string; clue: string }[] = []
  for (let visit = 0; visit < 4; visit++) {
    await start(page).click()
    const shown = { front: await prompt(page).innerText(), clue: await hint(page).innerText() }
    for (let reload = 0; reload < 3; reload++) {
      await page.reload()
      await start(page).click()
      await expect(prompt(page)).toHaveText(shown.front)
      await expect(hint(page)).toHaveText(shown.clue)
    }
    if (seen.length) expect(shown.clue).not.toBe(seen.at(-1)!.clue)
    seen.push(shown)
    // Passing leaves the item at this step, so its next visit is another easier puzzle.
    await card(page).getByRole('button', { name: 'Reveal', exact: true }).click()
    await expect(answer(page)).toHaveText(granted.text)
    await card(page).getByRole('button', { name: 'Skip', exact: true }).click()
    await expect(card(page)).toHaveCount(0)
  }
  for (const [before, after] of seen.slice(1).map((shown, index) => [seen[index]!, shown] as const))
    expect(after.front).not.toBe(before.front)
  const easier = [
    "Don't take __________ __________ granted.",
    "Don't __________ it for __________.",
    "Don't take it for __________.",
  ]
  for (const { front } of seen) expect(easier).toContain(front)
})
