import { expect, it } from 'vitest'
import { addressFromHash, hashFor } from '../src/composables/useAppNavigation'
import { coachText } from '../src/composables/useCoachSubmission'

const shown = ['en', 'de'] as const

it('reads the learning language and page from the address', () => {
  for (const page of ['coach', 'library', 'settings'] as const) {
    expect(addressFromHash(`#de/${page}`, shown)).toEqual({ language: 'de', page })
    expect(addressFromHash(hashFor('de', page), shown)).toEqual({ language: 'de', page })
    // Bookmarks from before learning languages open the first shown language.
    expect(addressFromHash(`#${page}`, shown)).toEqual({ language: 'en', page })
    expect(addressFromHash(`#${page}`, ['de', 'en'])).toEqual({ language: 'de', page })
  }
  expect(addressFromHash('#de', shown)).toEqual({ language: 'de', page: 'entry' })
  expect(addressFromHash('#en', shown)).toEqual({ language: 'en', page: 'entry' })
  expect(addressFromHash('#de/other', shown)).toEqual({ language: 'de', page: 'entry' })
  for (const hash of ['', '#practice', '#other', '#fr', '#fr/library', '#library/de'])
    expect(addressFromHash(hash, shown)).toEqual({ language: 'en', page: 'entry' })
})

it('opens the first shown language for a hidden one', () => {
  expect(addressFromHash('#en/library', ['de'])).toEqual({ language: 'de', page: 'entry' })
  expect(addressFromHash('', ['de', 'en'])).toEqual({ language: 'de', page: 'entry' })
})

it('keeps an open card at its language’s Practice address', () => {
  expect(hashFor('de', 'card')).toBe('#de')
  expect(hashFor('en', 'entry')).toBe('#en')
  expect(hashFor('en', 'settings')).toBe('#en/settings')
})

it('keeps pasted Coach material in the existing single-line request shape', () => {
  expect(coachText('  by and large\r\nIt worked.\n\nMostly.  ')).toBe(
    'by and large It worked. Mostly.',
  )
  expect(coachText(' \r\n ')).toBe('')
})
