import type { Page } from '@playwright/test'
import { extraPackage, texts } from './extra-package'
import { installFakeMedia } from './fake-media'
import { expect, test } from './fixtures'
import {
  libraryPhrase,
  phraseId,
  phraseSearch,
  publishPackage,
  rateNew,
  savedTakes,
  moveServerClock,
  reloadFresh,
  phraseItem,
} from './helpers'

const tab = (page: Page, title: string) =>
  page.getByRole('navigation').getByRole('button', { name: title, exact: true })
const picker = (page: Page) => page.getByRole('combobox', { name: 'Lesson', exact: true })

async function choose(page: Page, title: string) {
  await picker(page).click()
  await page.getByRole('option', { name: title }).click()
}

async function deleteLesson(page: Page, title: string) {
  await choose(page, title)
  await page.getByRole('button', { name: 'Delete lesson', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: `Delete lesson “${title}”?` })
  await expect(dialog).toBeVisible()
  return dialog
}

const phrase = (index: number, text: string) => ({
  ...phraseItem(`lesson-item-${index}`, text),
  detailed_explanation: `Longer help for ${text}`,
})
const unit = (lesson_id: string, title: string, phrases: ReturnType<typeof phrase>[]) => ({
  lesson_id,
  title,
  phrases,
})
const lessons = [
  unit('shared', 'Shared', [phrase(1, texts[0])]),
  unit('other', 'Other', [phrase(2, texts[1])]),
]

test('moving a studied phrase keeps its schedule, take and original lesson in completed history', async ({
  page,
}) => {
  await installFakeMedia(page)
  await page.goto('/')
  await publishPackage(page, { ...extraPackage, lessons }, 2)
  await tab(page, 'Practice').click()
  await choose(page, 'Shared · Extra course')
  await page.getByRole('button', { name: 'Start' }).click()
  await page.getByRole('button', { name: 'Record a take' }).click()
  await expect(page.getByRole('button', { name: 'Stop recording' })).toBeVisible()
  await page.getByRole('button', { name: 'Stop recording' }).click()
  await expect(page.getByTestId('practice-phrase')).toBeVisible()
  await rateNew(page)
  const id = await phraseId(page, texts[0])
  await expect.poll(async () => (await savedTakes(page, texts[0])).length).toBe(1)
  const readDetails = async () => (await page.request.get(`/api/phrases/${id}`)).json()
  const before = await readDetails()
  expect(before.due_date).toBeTruthy()

  await tab(page, 'Library').click()
  await libraryPhrase(page, texts[0]).click()
  await page.getByRole('button', { name: 'More actions' }).click()
  await page.getByRole('button', { name: 'Move to another lesson…' }).click()
  const move = page.getByRole('dialog', { name: 'Move to another lesson' })
  await move
    .getByRole('combobox', { name: 'Lesson' })
    .selectOption({ label: 'Other · Extra course' })
  await move.getByRole('button', { name: 'Move', exact: true }).click()
  await expect(page.getByText(/Lesson: Other/)).toBeVisible()
  await expect(page.getByText(`Next due: ${before.due_date}`, { exact: true })).toBeVisible()
  expect(await readDetails()).toMatchObject({
    id,
    due_date: before.due_date,
    sentences: before.sentences,
  })
  await page.getByRole('button', { name: 'Recording history' }).click()
  await expect(page.getByRole('button', { name: 'Mine' })).toBeVisible()
  await page.getByRole('button', { name: /Back/ }).click()
  await expect(libraryPhrase(page, texts[0])).toHaveCount(0)
  await phraseSearch(page).fill(texts[0])
  await expect(libraryPhrase(page, texts[0])).toBeVisible()

  await tab(page, 'Practice').click()
  await page.getByRole('button', { name: 'See today’s phrases' }).click()
  await expect(page.getByRole('list', { name: 'Today’s phrases' })).toContainText('Shared')
  const due = new Date(`${before.due_date}T12:00:00Z`)
  due.setUTCDate(due.getUTCDate() + 1)
  await moveServerClock(page, due.toISOString())
  const settings = await (await page.request.get('/api/settings')).json()
  const limits = await page.request.patch('/api/settings', {
    data: { ...settings, daily_new_limit: 0 },
  })
  expect(limits.ok()).toBeTruthy()
  await reloadFresh(page)
  await choose(page, 'Other · Extra course')
  await page.getByRole('button', { name: 'Start' }).click()
  await expect(page.locator('article.practice-card')).toBeVisible()
  const moved = (await (await page.request.get('/api/practice/current?language=en')).json()).card
  expect(moved.phrase_id).toBe(id)
})

test('lesson deletion confirms both languages and refreshes its counts when a phrase arrives', async ({
  page,
}) => {
  await page.goto('/#en/library')
  await publishPackage(page, { ...extraPackage, lessons }, 2)
  const german = {
    ...extraPackage,
    package_id: 'shared-german',
    learning_language: 'de',
    meaning_language: 'ru',
    lessons: [unit('shared', 'Shared', [phrase(3, 'Guten Morgen.')])],
  }
  await publishPackage(page, german, 1)
  await reloadFresh(page)
  const dialog = await deleteLesson(page, 'Shared')
  await expect(dialog).toContainText('removes 2 phrases and their saved recordings')
  await expect(dialog.getByRole('list', { name: 'Phrases by language' })).toContainText(
    'English · 1',
  )
  await expect(dialog).toContainText('German · 1')
  await dialog.getByRole('button', { name: 'Cancel' }).click()
  await expect(dialog).toHaveCount(0)
  await expect(libraryPhrase(page, texts[0])).toBeVisible()

  await page.getByRole('button', { name: 'Delete lesson', exact: true }).click()
  await expect(dialog).toBeVisible()
  await publishPackage(
    page,
    {
      ...extraPackage,
      package_id: 'shared-addition',
      lessons: [unit('shared', 'Shared', [phrase(4, texts[2])])],
    },
    1,
  )
  await dialog.getByRole('button', { name: 'Delete permanently' }).click()
  await expect(dialog).toContainText('removes 3 phrases')
  await expect(dialog).toContainText('English · 2')
  await dialog.getByRole('button', { name: 'Delete permanently' }).click()
  await expect(
    page.getByRole('status').filter({ hasText: 'Deleted lesson “Shared”.' }),
  ).toBeVisible()
  await expect(picker(page)).toHaveAttribute('placeholder', 'All lessons')
  await expect(libraryPhrase(page, texts[1])).toBeVisible()
  await expect(libraryPhrase(page, texts[2])).toHaveCount(0)
  await tab(page, 'Practice').click()
  await expect(picker(page)).toHaveAttribute('placeholder', 'All lessons')
  await expect(page.getByRole('button', { name: 'Start' })).toBeEnabled()
})

test('open today lists drop deleted phrases before paging while practice totals remain', async ({
  page,
  context,
  baseURL,
}) => {
  const remaining = Array.from({ length: 5 }, (_, index) =>
    phrase(10 + index, `Kept practice phrase ${index + 1}.`),
  )
  await publishPackage(
    page,
    {
      ...extraPackage,
      lessons: [
        unit('one', 'Individual deletion', [phrase(1, texts[0])]),
        unit('two', 'Lesson deletion', [phrase(2, texts[1])]),
        unit('remaining', 'Other practiced phrases', remaining),
      ],
    },
    7,
  )
  const settings = await (await page.request.get('/api/settings')).json()
  const changed = await page.request.patch('/api/settings', {
    data: { ...settings, daily_new_limit: 7, weekly_target: 2 },
  })
  expect(changed.ok()).toBeTruthy()
  await page.goto('/')
  await page.getByRole('button', { name: 'Start' }).click()
  for (let index = 0; index < 7; index++) await rateNew(page)
  await page.getByRole('button', { name: 'See today’s phrases' }).click()
  const today = page.getByRole('list', { name: 'Today’s phrases' })
  const rows = today.getByRole('listitem')
  await expect(rows).toHaveCount(5)
  await page.getByRole('button', { name: 'More', exact: true }).click()
  await expect(rows).toHaveCount(7)

  const mutator = await context.newPage()
  await mutator.goto(`${baseURL}/#en/library`)
  await libraryPhrase(mutator, texts[0]).click()
  await mutator.getByRole('button', { name: 'More actions' }).click()
  await mutator.getByRole('button', { name: 'Delete phrase…' }).click()
  await mutator.getByRole('button', { name: 'Delete permanently' }).click()
  await expect(mutator.getByText(`Deleted “${texts[0]}”.`)).toBeVisible()
  await page.bringToFront()
  await expect(rows).toHaveCount(6)
  await expect(today).not.toContainText(texts[0])
  await page.getByRole('button', { name: 'See today’s phrases' }).click()
  await page.getByRole('button', { name: 'See today’s phrases' }).click()
  await expect(rows).toHaveCount(6)

  const deletion = await deleteLesson(mutator, 'Lesson deletion')
  await deletion.getByRole('button', { name: 'Delete permanently' }).click()
  await expect(mutator.getByText('Deleted lesson “Lesson deletion”.')).toBeVisible()
  await page.bringToFront()
  await expect(rows).toHaveCount(5)
  await expect(today).not.toContainText(texts[1])
  for (const item of remaining) await expect(today).toContainText(item.target)
  await expect(page.getByRole('button', { name: 'More', exact: true })).toHaveCount(0)

  const last = await deleteLesson(mutator, 'Other practiced phrases')
  await last.getByRole('button', { name: 'Delete permanently' }).click()
  await expect(mutator.getByText('Deleted lesson “Other practiced phrases”.')).toBeVisible()
  await page.bringToFront()
  await expect(rows).toHaveCount(0)
  await expect(page.getByTestId('streak')).toContainText('1-day')
  await expect(page.getByTestId('best-streak')).toContainText('1 day')
  await expect(page.getByTestId('week')).toContainText('1 of 2 days')
  await expect(page.getByTestId('today-title')).toContainText('7')
})
