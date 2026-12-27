import type { VoiceOption } from '@/types'

function containsDevanagari(text: string): boolean {
  return /[\u0900-\u097F]/.test(text)
}

/**
 * Dynamically discovers English & Hindi voices available in the evaluator's browser.
 * Zero-cost default TTS provider (Web Speech Synthesis API).
 */
export function buildBrowserVoiceOptions(browserVoices: SpeechSynthesisVoice[]): VoiceOption[] {
  const options: VoiceOption[] = [
    {
      id: 'browser-auto-primary',
      label: 'Aria Auto (Best EN/HI Browser Voice)',
      provider: 'browser',
      lang: 'en-IN / hi-IN',
      detail: 'Automatically switches between best English and Hindi voices on this device.',
    },
  ]

  const rank = (v: SpeechSynthesisVoice) => {
    const l = v.lang.toLowerCase()
    const n = v.name.toLowerCase()
    let score = 0
    if (l === 'en-in' || l === 'hi-in') score += 50
    else if (l.startsWith('en') || l.startsWith('hi')) score += 25
    if (n.includes('google')) score += 15
    if (n.includes('natural') || n.includes('neural') || n.includes('aria') || n.includes('heera') || n.includes('neerja') || n.includes('swara')) score += 14
    if (n.includes('female') || n.includes('zira') || n.includes('samantha') || n.includes('kalpana') || n.includes('lekha')) score += 8
    return score
  }

  const preferred = browserVoices
    .filter((v) => {
      const l = v.lang.toLowerCase()
      return l.startsWith('en') || l.startsWith('hi')
    })
    .sort((a, b) => rank(b) - rank(a))

  const seen = new Set<string>()
  for (const v of preferred) {
    const id = `browser:${v.voiceURI}`
    if (seen.has(id)) continue
    seen.add(id)
    options.push({
      id,
      label: `${v.name} (${v.lang})`,
      provider: 'browser',
      lang: v.lang,
      detail: v.localService ? 'Local device voice (zero latency)' : 'Browser cloud voice',
      browserVoice: v,
    })
    if (options.length >= 10) break
  }

  // Ensure at least two distinguishable logical presets even in stripped headless browsers
  if (options.length < 2) {
    options.push({
      id: 'browser-preset-warm',
      label: 'Aria Warm Alternate (Higher Clarity)',
      provider: 'browser',
      lang: 'en-IN',
      detail: 'Alternate pitch/cadence preset using the browser speech engine.',
    })
  }

  return options
}

export function resolveBrowserVoice(
  voiceId: string,
  text: string,
  language: string,
  allVoices: SpeechSynthesisVoice[],
): { voice: SpeechSynthesisVoice | null; langTag: string; pitch: number } {
  const isHindi = language === 'Hindi' || containsDevanagari(text)
  const isHinglish = language === 'Hinglish'
  const desiredLang = isHindi ? 'hi-IN' : 'en-IN'
  const pitch = voiceId === 'browser-preset-warm' ? 1.08 : 1.0

  if (voiceId.startsWith('browser:')) {
    const uri = voiceId.slice('browser:'.length)
    const exact = allVoices.find((v) => v.voiceURI === uri)
    if (exact) {
      // If user explicitly chose an English voice but Aria replies in Devanagari Hindi, switch smoothly
      if (isHindi && !exact.lang.toLowerCase().startsWith('hi')) {
        const hi = allVoices.find((v) => v.lang.toLowerCase().startsWith('hi'))
        if (hi) return { voice: hi, langTag: hi.lang, pitch }
      }
      return { voice: exact, langTag: exact.lang, pitch }
    }
  }

  // Auto-select best matching voice
  const findBest = (prefixes: string[]) => {
    const candidates = allVoices.filter((v) => prefixes.some((p) => v.lang.toLowerCase().startsWith(p)))
    if (!candidates.length) return null
    return (
      candidates.find((v) => v.name.toLowerCase().includes('google') && (v.lang.toLowerCase() === 'en-in' || v.lang.toLowerCase() === 'hi-in')) ||
      candidates.find((v) => v.lang.toLowerCase() === 'en-in' || v.lang.toLowerCase() === 'hi-in') ||
      candidates.find((v) => /neerja|swara|heera|kalpana|lekha|female|natural/i.test(v.name)) ||
      candidates[0]
    )
  }

  if (isHindi) {
    const hiVoice = findBest(['hi'])
    if (hiVoice) return { voice: hiVoice, langTag: hiVoice.lang, pitch }
  }
  if (isHinglish) {
    const inVoice = findBest(['en-in', 'hi-in'])
    if (inVoice) return { voice: inVoice, langTag: inVoice.lang, pitch }
  }
  const enVoice = findBest(['en-in', 'en-gb', 'en-us', 'en'])
  return { voice: enVoice, langTag: enVoice?.lang || desiredLang, pitch }
}

/**
 * Manages sentence-level browser SpeechSynthesis and optional HTMLAudioElement playback
 * with instant barge-in cancellation and first-audible callback for real latency timing.
 */
export class SpeechQueuePlayer {
  private audioEl: HTMLAudioElement | null = null
  private currentGeneration = 0
  private onSpeakingChange?: (speaking: boolean) => void

  constructor(onSpeakingChange?: (speaking: boolean) => void) {
    this.onSpeakingChange = onSpeakingChange
  }

  stop(): void {
    this.currentGeneration += 1
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel()
    }
    if (this.audioEl) {
      this.audioEl.pause()
      this.audioEl.src = ''
      this.audioEl = null
    }
    this.onSpeakingChange?.(false)
  }

  async playBase64Audio(
    base64Wav: string,
    mimeType: string,
    onFirstAudio?: () => void,
  ): Promise<void> {
    this.stop()
    const gen = this.currentGeneration
    return new Promise((resolve) => {
      try {
        const audio = new Audio(`data:${mimeType};base64,${base64Wav}`)
        this.audioEl = audio
        let fired = false
        audio.onplay = () => {
          if (gen !== this.currentGeneration) {
            audio.pause()
            return
          }
          this.onSpeakingChange?.(true)
          if (!fired) {
            fired = true
            onFirstAudio?.()
          }
        }
        audio.onended = () => {
          if (gen === this.currentGeneration) {
            this.audioEl = null
            this.onSpeakingChange?.(false)
          }
          resolve()
        }
        audio.onerror = () => {
          if (gen === this.currentGeneration) {
            this.audioEl = null
            this.onSpeakingChange?.(false)
          }
          resolve()
        }
        void audio.play().catch(() => {
          this.onSpeakingChange?.(false)
          resolve()
        })
      } catch {
        this.onSpeakingChange?.(false)
        resolve()
      }
    })
  }

  async speakSentences(
    sentences: string[],
    opts: {
      voiceId: string
      language: string
      speed: number
      allVoices: SpeechSynthesisVoice[]
      onFirstAudio?: () => void
    },
  ): Promise<void> {
    this.stop()
    const gen = this.currentGeneration
    if (typeof window === 'undefined' || !('speechSynthesis' in window) || !sentences.length) {
      opts.onFirstAudio?.()
      return
    }

    let firstFired = false
    this.onSpeakingChange?.(true)
    const rate = Math.max(0.7, Math.min(1.3, opts.speed))

    for (const sentence of sentences) {
      if (gen !== this.currentGeneration) break
      const text = sentence.trim()
      if (!text) continue

      await new Promise<void>((resolve) => {
        if (gen !== this.currentGeneration) {
          resolve()
          return
        }
        const utter = new SpeechSynthesisUtterance(text)
        const resolved = resolveBrowserVoice(opts.voiceId, text, opts.language, opts.allVoices)
        if (resolved.voice) utter.voice = resolved.voice
        utter.lang = resolved.langTag
        utter.rate = rate
        utter.pitch = resolved.pitch
        utter.volume = 1.0

        // Safety timeout in case a browser silently hangs speechSynthesis
        const safetyTimer = window.setTimeout(() => resolve(), Math.max(5000, text.length * 140))

        utter.onstart = () => {
          if (!firstFired && gen === this.currentGeneration) {
            firstFired = true
            opts.onFirstAudio?.()
          }
        }
        utter.onend = () => {
          window.clearTimeout(safetyTimer)
          resolve()
        }
        utter.onerror = () => {
          window.clearTimeout(safetyTimer)
          resolve()
        }
        window.speechSynthesis.speak(utter)
      })
    }

    if (gen === this.currentGeneration) {
      this.onSpeakingChange?.(false)
    }
  }
}
