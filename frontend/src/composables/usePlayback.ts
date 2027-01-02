import { computed, onUnmounted, ref } from 'vue'
import { setAudioSession } from '../audioSession'
import { referenceAudio } from '../referenceAudio'
import type { StoredTake } from '../practiceTypes'
import type { Recording } from '../studyTypes'

type Clip = { url: string; reference?: boolean; durationMs?: number | null }

export function usePlayback() {
  let playing: HTMLAudioElement | null = null
  const playingUrl = ref<string | null>(null)
  const active = computed(() => playingUrl.value !== null)
  const error = ref('')
  const objectUrls: string[] = []
  let comparisonTimer: number | null = null
  let preparation = 0

  function clearTimer() {
    if (comparisonTimer !== null) window.clearTimeout(comparisonTimer)
    comparisonTimer = null
  }

  function objectUrl(audio: Blob) {
    const url = URL.createObjectURL(audio)
    objectUrls.push(url)
    return url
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
    for (const url of objectUrls.splice(0)) URL.revokeObjectURL(url)
    setAudioSession('auto')
  }

  async function playClips([clip, ...remaining]: Clip[], prepared?: HTMLAudioElement) {
    if (!clip) return stop()
    error.value = ''
    setAudioSession('playback')
    const audio = prepared ?? new Audio()
    // WebKit grants media permission for this element when loaded during the button gesture.
    if (clip.reference && !prepared) audio.load()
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
      if (clip.reference) {
        const reference = await referenceAudio(clip.url)
        if (playing !== audio) return
        audio.src = objectUrl(reference)
      } else audio.src = clip.url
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

  function play(url: string) {
    stop()
    return playClips([{ url }])
  }

  function playReference(url: string, prepared?: HTMLAudioElement) {
    stop()
    return playClips([{ url, reference: true }], prepared)
  }

  function preparePlay() {
    const sequence = ++preparation
    const audio = new Audio()
    audio.load()
    return (url: string) => {
      if (sequence === preparation) return playReference(url, audio)
    }
  }

  function compareUrl(url: string, referenceUrl?: string, durationMs?: number | null) {
    const learner = { url, durationMs }
    return playClips(referenceUrl ? [{ url: referenceUrl, reference: true }, learner] : [learner])
  }

  function compare(recording: Recording, referenceUrl?: string) {
    stop()
    return compareUrl(recording.url, referenceUrl, recording.duration_ms)
  }

  function compareTake(take: StoredTake, referenceUrl?: string) {
    stop()
    const local = objectUrl(new Blob([take.audio], { type: take.mime_type }))
    return compareUrl(local, referenceUrl, take.duration_ms)
  }

  function background() {
    if (document.hidden) stop()
  }

  document.addEventListener('visibilitychange', background)
  onUnmounted(() => {
    document.removeEventListener('visibilitychange', background)
    stop()
  })
  return { play, playReference, preparePlay, compare, compareTake, stop, active, playingUrl, error }
}
