import type { BrowserContext } from '@playwright/test'

export type MediaSourceWindow = Window & { __mediaSource: (src: string) => string }

// A reference plays from its copy on the device, whose own address does not name the sentence.
export async function nameMediaSources(context: BrowserContext) {
  await context.addInitScript(() => {
    const downloads = new WeakMap<Blob, string>()
    const sources = new Map<string, string>()
    const blob = Response.prototype.blob
    Response.prototype.blob = async function () {
      const copy = await blob.call(this)
      downloads.set(copy, this.url)
      return copy
    }
    const create = URL.createObjectURL
    URL.createObjectURL = (object) => {
      const url = create.call(URL, object)
      const source = object instanceof Blob ? downloads.get(object) : undefined
      if (source) sources.set(url, source)
      return url
    }
    const host = window as unknown as MediaSourceWindow
    host.__mediaSource = (src) => sources.get(src) ?? src
  })
}
