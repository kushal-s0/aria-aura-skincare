import { useEffect, useMemo, useState } from 'react'
import { api } from '@/lib/api'
import { buildBrowserVoiceOptions } from '@/lib/tts'
import type { VoiceOption } from '@/types'

export function useVoices(sarvamAvailable: boolean) {
  const [browserVoices, setBrowserVoices] = useState<SpeechSynthesisVoice[]>([])
  const [sarvamVoices, setSarvamVoices] = useState<VoiceOption[]>([])

  useEffect(() => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return

    const load = () => {
      const list = window.speechSynthesis.getVoices() || []
      setBrowserVoices(list)
    }
    load()
    window.speechSynthesis.onvoiceschanged = load
    return () => {
      if ('speechSynthesis' in window) {
        window.speechSynthesis.onvoiceschanged = null
      }
    }
  }, [])

  useEffect(() => {
    if (!sarvamAvailable) {
      setSarvamVoices([])
      return
    }
    let active = true
    api
      .getBackendVoices()
      .then((res) => {
        if (!active || !res.sarvam_available) return
        setSarvamVoices(
          res.sarvam_voices.map((v) => ({
            id: v.id,
            label: v.label,
            provider: 'sarvam',
            lang: v.lang,
            detail: 'Sarvam AI Bulbul (uses free signup credits; auto-falls back to browser)',
          })),
        )
      })
      .catch(() => {
        if (active) setSarvamVoices([])
      })
    return () => {
      active = false
    }
  }, [sarvamAvailable])

  const voiceOptions = useMemo(() => {
    return [...buildBrowserVoiceOptions(browserVoices), ...sarvamVoices]
  }, [browserVoices, sarvamVoices])

  return { browserVoices, voiceOptions }
}
