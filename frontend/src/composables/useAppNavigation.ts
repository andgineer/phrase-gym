import { onMounted, onUnmounted, ref, watch, type Ref } from 'vue'
import type { LearningLanguage } from '../languages'

export type Page = 'entry' | 'library' | 'coach' | 'settings'
export type Screen = Page | 'card'
export type Address = { language: LearningLanguage; page: Page }

const pages: Page[] = ['library', 'coach', 'settings']
const isPage = (value: string): value is Page => (pages as string[]).includes(value)

// `#de/library`; an address naming no shown language, such as an old bookmark, opens the first one.
export function addressFromHash(hash: string, shown: readonly LearningLanguage[]): Address {
  const fallback = shown[0] ?? 'en'
  const [first = '', second] = hash.replace(/^#/, '').split('/')
  if (isPage(first) && second === undefined) return { language: fallback, page: first }
  const language = shown.find((item) => item === first)
  if (!language) return { language: fallback, page: 'entry' }
  return { language, page: second && isPage(second) ? second : 'entry' }
}

export function hashFor(language: LearningLanguage, screen: Screen): string {
  return screen === 'entry' || screen === 'card' ? `#${language}` : `#${language}/${screen}`
}

export const pageOf = (screen: Screen): Page => (screen === 'card' ? 'entry' : screen)

export function useAppNavigation(
  navigate: (page: Page, language: LearningLanguage) => Promise<void>,
  shown: Ref<readonly LearningLanguage[]>,
) {
  const initial = addressFromHash(window.location.hash, shown.value)
  const screen = ref<Screen>(initial.page)
  const language = ref<LearningLanguage>(initial.language)
  let pending = Promise.resolve()
  let resolved = false

  // Replacing the address keeps tabs and language buttons out of the browser history.
  function show(next: Screen) {
    screen.value = next
    window.history.replaceState(
      null,
      '',
      `${window.location.pathname}${window.location.search}${hashFor(language.value, next)}`,
    )
  }

  function select(next: Page, nextLanguage: LearningLanguage = language.value) {
    pending = pending.then(() => navigate(next, nextLanguage))
    return pending
  }

  // Before any page renders, the address is read again against the loaded line and rewritten.
  function resolve() {
    const address = addressFromHash(window.location.hash, shown.value)
    screen.value = address.page
    language.value = address.language
    resolved = true
    show(address.page)
  }

  // A hidden or deleted language, here or on another device, leaves the current tab in place.
  watch(shown, (list) => {
    const first = list[0]
    if (resolved && first && !list.includes(language.value))
      void select(pageOf(screen.value), first)
  })

  const hashChanged = () => {
    const address = addressFromHash(window.location.hash, shown.value)
    void select(address.page, address.language)
  }
  onMounted(() => window.addEventListener('hashchange', hashChanged))
  onUnmounted(() => window.removeEventListener('hashchange', hashChanged))
  return { screen, language, show, select, resolve }
}
