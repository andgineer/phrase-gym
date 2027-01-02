import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { usePlayback } from '../src/composables/usePlayback'
import { referenceAudio } from '../src/referenceAudio'
import type { StoredTake } from '../src/practiceTypes'

vi.mock('vue', async (original) => ({
  ...(await original<typeof import('vue')>()),
  onUnmounted: vi.fn(),
}))

vi.mock('../src/referenceAudio', () => ({ referenceAudio: vi.fn() }))

const copies = new Map<Blob, string>()

class AudioStub {
  static played: AudioStub[] = []
  static loaded: AudioStub[] = []
  onended: (() => void) | null = null
  onpause: (() => void) | null = null
  onerror: (() => void) | null = null
  ended = false
  constructor(public src = '') {}
  load() {
    AudioStub.loaded.push(this)
  }
  play() {
    AudioStub.played.push(this)
    return Promise.resolve()
  }
  pause() {
    this.onpause?.()
  }
}
const take = {
  audio: new Uint8Array([1, 2]).buffer,
  mime_type: 'audio/webm',
  duration_ms: 2000,
} as StoredTake

beforeEach(() => {
  vi.useFakeTimers()
  AudioStub.played = []
  AudioStub.loaded = []
  vi.stubGlobal('Audio', AudioStub)
  vi.stubGlobal('window', globalThis)
  vi.stubGlobal('document', { addEventListener: vi.fn(), removeEventListener: vi.fn() })
  vi.stubGlobal('navigator', {})
  vi.mocked(referenceAudio).mockImplementation(async (url) => {
    const copy = new Blob([url])
    copies.set(copy, `blob:${url}`)
    return copy
  })
  vi.spyOn(URL, 'createObjectURL').mockImplementation(
    (blob) => copies.get(blob as Blob) ?? 'blob:take',
  )
  vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {})
})
afterEach(() => {
  vi.useRealTimers()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

it('keeps the local take available through the reference and releases it after the learner ends', async () => {
  const playback = usePlayback()
  await playback.compareTake(take, '/reference')
  const reference = AudioStub.played[0]!
  expect(reference.src).toBe('blob:/reference')
  await vi.advanceTimersByTimeAsync(10_000)
  expect(AudioStub.played).toHaveLength(1)
  reference.onended?.()
  const learner = AudioStub.played[1]!
  expect(learner.src).toBe('blob:take')
  expect(URL.revokeObjectURL).not.toHaveBeenCalled()
  reference.onended?.()
  expect(AudioStub.played).toHaveLength(2)
  learner.onended?.()
  expect(playback.active.value).toBe(false)
  expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:take')
})

it('uses the recorded duration fallback only for the learner clip', async () => {
  const playback = usePlayback()
  await playback.compareTake(take, '/reference')
  AudioStub.played[0]!.onended?.()
  await vi.advanceTimersByTimeAsync(2999)
  expect(playback.active.value).toBe(true)
  await vi.advanceTimersByTimeAsync(1)
  expect(playback.active.value).toBe(false)
  expect(AudioStub.played).toHaveLength(2)
  expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:take')
})

it.each(['pause', 'error', 'stop'] as const)(
  '%s during the reference cancels the pending learner clip',
  async (action) => {
    const playback = usePlayback()
    await playback.compareTake(take, '/reference')
    const reference = AudioStub.played[0]!
    if (action === 'pause') reference.pause()
    else if (action === 'error') reference.onerror?.()
    else playback.stop()
    reference.onended?.()
    await vi.advanceTimersByTimeAsync(10_000)
    expect(AudioStub.played).toHaveLength(1)
    expect(playback.active.value).toBe(false)
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:take')
    expect(playback.error.value).toBe(action === 'error' ? 'Audio playback failed.' : '')
  },
)

it('new playback cancels the old learner fallback and late events', async () => {
  const playback = usePlayback()
  await playback.compareTake(take)
  const learner = AudioStub.played[0]!
  await playback.play('/another-take')
  learner.onended?.()
  learner.onerror?.()
  await vi.advanceTimersByTimeAsync(10_000)
  expect(AudioStub.played).toHaveLength(2)
  expect(AudioStub.played[1]!.src).toBe('/another-take')
  expect(playback.active.value).toBe(true)
  expect(playback.error.value).toBe('')
  playback.stop()
})

it('prepares a source-less element and uses it for one playback', async () => {
  const playback = usePlayback()
  const play = playback.preparePlay()
  expect(AudioStub.loaded.map((audio) => audio.src)).toEqual([''])
  expect(AudioStub.played).toEqual([])
  expect(playback.active.value).toBe(false)
  await play('/reference')
  await play('/second-reference')
  expect(AudioStub.played).toEqual(AudioStub.loaded)
  expect(AudioStub.played[0]!.src).toBe('blob:/reference')
  playback.stop()
})

it('stopping playback cancels an unused preparation', async () => {
  const playback = usePlayback()
  const play = playback.preparePlay()
  playback.stop()
  await play('/reference')
  expect(AudioStub.played).toEqual([])
  expect(playback.active.value).toBe(false)
})

it('a pressed reference claims its element during the gesture and waits for its copy', async () => {
  let arrive!: (copy: Blob) => void
  vi.mocked(referenceAudio).mockReturnValue(new Promise((resolve) => (arrive = resolve)))
  const playback = usePlayback()
  const finished = playback.playReference('/reference')
  expect(AudioStub.loaded.map((audio) => audio.src)).toEqual([''])
  expect(playback.playingUrl.value).toBe('/reference')
  expect(AudioStub.played).toEqual([])
  arrive(new Blob(['audio']))
  await finished
  expect(AudioStub.played).toEqual(AudioStub.loaded)
  AudioStub.played[0]!.onended?.()
  expect(URL.revokeObjectURL).toHaveBeenCalledOnce()
})

it('a copy that arrives after playback stopped stays silent', async () => {
  let arrive!: (copy: Blob) => void
  vi.mocked(referenceAudio).mockReturnValue(new Promise((resolve) => (arrive = resolve)))
  const playback = usePlayback()
  const finished = playback.playReference('/reference')
  playback.stop()
  arrive(new Blob(['audio']))
  await finished
  expect(AudioStub.played).toEqual([])
  expect(URL.createObjectURL).not.toHaveBeenCalled()
})

it('a failed download reports the problem and leaves playback free', async () => {
  vi.mocked(referenceAudio).mockRejectedValue(new Error('Request failed (503)'))
  const playback = usePlayback()
  await playback.playReference('/reference')
  expect(playback.active.value).toBe(false)
  expect(playback.error.value).toContain('Audio playback failed')
})
