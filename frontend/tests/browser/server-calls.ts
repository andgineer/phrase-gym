import type { Page } from '@playwright/test'
import { expect } from './fixtures'

// Engines hide some media requests from the page's events, so the server's own log is counted.
export function serverCalls(page: Page, logs: () => string) {
  const active = new Set<object>()
  page.on('request', (request) => active.add(request))
  for (const event of ['requestfinished', 'requestfailed'] as const)
    page.on(event as 'requestfinished', (request) => active.delete(request))
  let from = logs().length

  // A request of the test itself, once logged, shows that the log has caught up.
  async function settled() {
    await page.evaluate(
      () => new Promise((resolve) => requestAnimationFrame(() => setTimeout(resolve))),
    )
    await expect.poll(() => active.size).toBe(0)
    const marker = `/api/health?marker=${crypto.randomUUID()}`
    await page.request.get(marker)
    await expect.poll(() => logs().slice(from)).toContain(marker)
  }

  return {
    async ignore() {
      await settled()
      from = logs().length
    },
    // The application's calls since the last look, without the test's own marker.
    async take() {
      await settled()
      const text = logs().slice(from)
      from += text.length
      return [...text.matchAll(/"([A-Z]+) \/api(\S*) HTTP/g)]
        .map(([, method, path]) => `${method} ${path}`)
        .filter((call) => !call.includes('marker='))
        .sort()
    },
  }
}
