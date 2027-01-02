import { expect, test } from './fixtures'
import { extraPackage } from './extra-package'
import { phraseItem, publishPackage } from './helpers'
import { serverCalls } from './server-calls'

test('lesson filtering supports Escape, Enter and arrow navigation without losing keyboard focus', async ({
  page,
}) => {
  await publishPackage(page, extraPackage, 3)
  await page.goto('/')
  const lesson = page.getByRole('combobox', { name: 'Lesson', exact: true })
  const options = page.getByRole('option')
  await lesson.click()
  await lesson.pressSequentially('Small')
  await expect(options).toHaveText(['All lessons', 'Small talk · Extra course'])
  await expect(lesson).toHaveAttribute('aria-activedescendant', /.+/)
  await lesson.press('Escape')
  await expect(options).toHaveCount(0)
  await expect(lesson).toHaveValue('')
  await lesson.pressSequentially('Sm')
  await expect(options).toHaveText(['All lessons', 'Small talk · Extra course'])
  await expect(lesson).toHaveAttribute('aria-activedescendant', /.+/)
  await lesson.press('Enter')
  await expect(lesson).toHaveValue('Small talk · Extra course')
  await expect(lesson).toBeFocused()
  await lesson.press('ArrowDown')
  await lesson.press('ArrowUp')
  await lesson.press('Enter')
  await expect(lesson).toHaveValue('')
  await expect(page.getByTestId('lesson-counts')).toHaveText('0 due · 3 new')
})

test('a chosen lesson beyond the first page keeps its name and is read with one request', async ({
  page,
  workerServer,
}) => {
  const lessons = Array.from({ length: 25 }, (_, index) => ({
    lesson_id: `unit-${index + 1}`,
    title: `Unit ${index + 1}`,
    phrases: [phraseItem(`item-${index + 1}`, `That is phrase number ${index + 1}.`)],
  }))
  const packages = [lessons.slice(0, 20), lessons.slice(20)].map((part, index) => ({
    ...extraPackage,
    package_id: `later-${index}`,
    source_id: 'later',
    lessons: part,
  }))
  await publishPackage(page, packages[0]!, 20)
  await publishPackage(page, packages[1]!, 5)
  const calls = serverCalls(page, workerServer.logs)
  await page.goto('/')
  const lesson = page.getByRole('combobox', { name: 'Lesson', exact: true })
  await lesson.click()
  await page.getByRole('button', { name: 'More lessons' }).click()
  const options = page.getByRole('option')
  await expect(options).toHaveCount(26)
  await options.last().click()
  await expect(lesson).toHaveValue(/^Unit \d+ · /)
  const chosen = await lesson.inputValue()

  // Records every value the field shows, however briefly.
  await page.evaluate(() => {
    const seen = new Set<string>()
    const look = () => {
      const field = document.querySelector<HTMLInputElement>('input[role=combobox]')
      if (field) seen.add(field.value)
      requestAnimationFrame(look)
    }
    look()
    Object.assign(window, { shownLessons: seen })
  })
  let answer = true
  await page.route('**/api/lessons?*', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 200))
    if (answer) await route.continue()
    else await route.abort()
  })
  const tab = (name: string) =>
    page.getByRole('navigation', { name: 'Pages' }).getByRole('button', { name })
  // The learner's own write outdates the lists.
  const write = () =>
    page.evaluate(() =>
      ['practice', 'lessons'].forEach((topic) =>
        localStorage.setItem(`phrase-gym:topic:${topic}`, crypto.randomUUID()),
      ),
    )
  await tab('Library').click()
  await expect(page.getByRole('list', { name: 'Phrases' }).getByRole('listitem')).toHaveCount(1)
  const lessonCalls = async () =>
    (await calls.take()).filter((call) => call.startsWith('GET /lessons?'))

  await calls.ignore()
  await write()
  await tab('Practice').click()
  await expect(lesson).toHaveValue(chosen)
  await expect(page.getByRole('button', { name: 'Start', exact: true })).toBeEnabled()
  expect(await lessonCalls()).toHaveLength(1)
  await write()
  await page.evaluate(() => window.dispatchEvent(new Event('focus')))
  await expect(page.getByRole('button', { name: 'Start', exact: true })).toBeEnabled()
  expect(await lessonCalls()).toHaveLength(1)

  answer = false
  const failed = page.waitForEvent('requestfailed')
  await write()
  await tab('Library').click()
  await failed
  await expect(lesson).toHaveValue(chosen)
  expect(
    await page.evaluate(() => [
      ...(window as unknown as { shownLessons: Set<string> }).shownLessons,
    ]),
  ).toEqual([chosen])
})
