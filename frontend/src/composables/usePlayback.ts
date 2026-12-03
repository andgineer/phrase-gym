import { computed, onUnmounted, ref } from 'vue'
import { setAudioSession } from '../audioSession'
import type { StoredTake } from '../practiceTypes'
import type { Recording } from '../studyTypes'

type Clip = { url: string; durationMs?: number | null }

export function usePlayback() {
  let playing: HTMLAudioElement | null = null
  const playingUrl = ref<string | null>(null)
  const active = computed(() => playingUrl.value !== null)
  const error = ref('')
  let localUrl: string | null = null
  let comparisonTimer: number | null = null
  let preparation = 0

  function clearTimer() {
    if (comparisonTimer !== null) window.clearTimeout(comparisonTimer)
    comparisonTimer = null
  }

  function stop() {
    preparation++
    clearTimer()
    const current = playing
    playing = null
    if (current) {
      current.pause()
      current.src = ''
    }
    playingUrl.value = null
    if (localUrl) URL.revokeObjectURL(localUrl)
    localUrl = null
    setAudioSession('auto')
  }

  async function playClips([clip, ...remaining]: Clip[], prepared?: HTMLAudioElement) {
    if (!clip) return stop()
    error.value = ''
    setAudioSession('playback')
    const audio = prepared ?? new Audio()
    audio.src = clip.url
    playing = audio
    playingUrl.value = clip.url
    const advance = () => {
      if (playing !== audio) return
      clearTimer()
      playing = null
      audio.pause()
      audio.src = ''
      void playClips(remaining)
    }
    audio.onended = advance
    audio.onerror = () => {
      if (playing !== audio) return
      stop()
      error.value = 'Audio playback failed.'
    }
    audio.onpause = () => {
      if (playing === audio && !audio.ended) stop()
    }
    try {
      await audio.play()
      // Some browser WebM encoders omit duration metadata and never signal the final frame.
      if (playing === audio && clip.durationMs !== null && clip.durationMs !== undefined)
        comparisonTimer = window.setTimeout(advance, clip.durationMs + 1000)
    } catch (cause) {
      if (playing !== audio) return
      stop()
      error.value = `Audio playback failed: ${String(cause)}`
    }
  }

  function play(url: string, prepared?: HTMLAudioElement) {
    stop()
    return playClips([{ url }], prepared)
  }

  function preparePlay() {
    const sequence = ++preparation
    const audio = new Audio()
    // WebKit grants media permission for this element when loaded during the button gesture.
    audio.load()
    return (url: string) => {
      if (sequence === preparation) return play(url, audio)
    }
  }

  function compareUrl(url: string, referenceUrl?: string, durationMs?: number | null) {
    const learner = { url, durationMs }
    return playClips(referenceUrl ? [{ url: referenceUrl }, learner] : [learner])
  }

  function compare(recording: Recording, referenceUrl?: string) {
    stop()
    return compareUrl(recording.url, referenceUrl, recording.duration_ms)
  }

  function compareTake(take: StoredTake, referenceUrl?: string) {
    stop()
    localUrl = URL.createObjectURL(new Blob([take.audio], { type: take.mime_type }))
    return compareUrl(localUrl, referenceUrl, take.duration_ms)
  }

  function background() {
    if (document.hidden) stop()
  }

  document.addEventListener('visibilitychange', background)
  onUnmounted(() => {
    document.removeEventListener('visibilitychange', background)
    stop()
  })
  return { play, preparePlay, compare, compareTake, stop, active, playingUrl, error }
}
