import { useCallback, useEffect, useRef, useState } from 'react'
import { getStoredWorkspace, getWsBaseUrl } from '@/lib/api'
import { blobToBase64, encodeWavFromFloat32 } from '@/lib/audio'
import { SpeechQueuePlayer } from '@/lib/tts'
import { startVoiceActivityDetector, type VadController } from '@/lib/vad'
import type {
  CallState,
  HandoffDetails,
  ToolLogEntry,
  TranscriptEntry,
  VoiceSettings,
} from '@/types'

interface UseVoiceCallOptions {
  settings: VoiceSettings
  browserVoices: SpeechSynthesisVoice[]
  onOrderUpdated?: (orderId: string, status: string) => void
  onCallSaved?: (callId: string) => void
}

export function useVoiceCall({
  settings,
  browserVoices,
  onOrderUpdated,
  onCallSaved,
}: UseVoiceCallOptions) {
  const [callState, setCallState] = useState<CallState>('idle')
  const [callId, setCallId] = useState<string | null>(null)
  const [transcript, setTranscript] = useState<TranscriptEntry[]>([])
  const [toolLogs, setToolLogs] = useState<ToolLogEntry[]>([])
  const [handoff, setHandoff] = useState<HandoffDetails | null>(null)
  const [lastLatencyMs, setLastLatencyMs] = useState<number | null>(null)
  const [avgLatencyMs, setAvgLatencyMs] = useState<number | null>(null)
  const [audioLevel, setAudioLevel] = useState(0)
  const [micActive, setMicActive] = useState(false)
  const [speakerActive, setSpeakerActive] = useState(false)
  const [vadEngine, setVadEngine] = useState<'silero-vad' | 'energy-vad' | null>(null)
  const [elapsedSeconds, setElapsedSeconds] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const [policyWarnings, setPolicyWarnings] = useState<string[]>([])
  const [ttsNotice, setTtsNotice] = useState<string | null>(null)
  const [endedSummary, setEndedSummary] = useState<Record<string, unknown> | null>(null)

  const wsRef = useRef<WebSocket | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const vadRef = useRef<VadController | null>(null)
  const playerRef = useRef<SpeechQueuePlayer | null>(null)
  const timerRef = useRef<number | null>(null)
  const pingRef = useRef<number | null>(null)
  const silenceCheckTimerRef = useRef<number | null>(null)
  const silenceEndTimerRef = useRef<number | null>(null)

  const settingsRef = useRef(settings)
  const voicesRef = useRef(browserVoices)
  const eosTimeRef = useRef<number | null>(null)
  const callActiveRef = useRef(false)
  const speakingStartedAtRef = useRef<number>(0)
  const isSpeakingRef = useRef(false)
  const latenciesRef = useRef<number[]>([])
  const checkinSentRef = useRef(false)

  settingsRef.current = settings
  voicesRef.current = browserVoices

  const clearSilenceTimers = useCallback(() => {
    if (silenceCheckTimerRef.current) {
      window.clearTimeout(silenceCheckTimerRef.current)
      silenceCheckTimerRef.current = null
    }
    if (silenceEndTimerRef.current) {
      window.clearTimeout(silenceEndTimerRef.current)
      silenceEndTimerRef.current = null
    }
  }, [])

  const armSilenceTimers = useCallback(() => {
    clearSilenceTimers()
    if (!callActiveRef.current) return
    const checkinMs = Math.max(5, settingsRef.current.silence_checkin_seconds) * 1000
    const endMs = Math.max(checkinMs + 3000, settingsRef.current.silence_end_seconds * 1000)

    if (!checkinSentRef.current) {
      silenceCheckTimerRef.current = window.setTimeout(() => {
        if (!callActiveRef.current || isSpeakingRef.current) return
        checkinSentRef.current = true
        wsRef.current?.send(JSON.stringify({ type: 'silence_timeout', stage: 'checkin' }))
      }, checkinMs)
    }

    silenceEndTimerRef.current = window.setTimeout(() => {
      if (!callActiveRef.current || isSpeakingRef.current) return
      wsRef.current?.send(JSON.stringify({ type: 'silence_timeout', stage: 'end' }))
    }, endMs)
  }, [clearSilenceTimers])

  const cleanupMedia = useCallback(() => {
    callActiveRef.current = false
    clearSilenceTimers()
    if (timerRef.current) {
      window.clearInterval(timerRef.current)
      timerRef.current = null
    }
    if (pingRef.current) {
      window.clearInterval(pingRef.current)
      pingRef.current = null
    }
    playerRef.current?.stop()
    vadRef.current?.stop()
    vadRef.current = null
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop())
      streamRef.current = null
    }
    setMicActive(false)
    setSpeakerActive(false)
    setAudioLevel(0)
  }, [clearSilenceTimers])

  useEffect(() => {
    playerRef.current = new SpeechQueuePlayer((speaking) => {
      isSpeakingRef.current = speaking
      setSpeakerActive(speaking)
      if (speaking) {
        speakingStartedAtRef.current = performance.now()
        clearSilenceTimers()
      } else if (callActiveRef.current) {
        setCallState((prev) => (prev === 'speaking' ? 'listening' : prev))
        armSilenceTimers()
      }
    })
    return () => {
      cleanupMedia()
      wsRef.current?.close()
    }
  }, [armSilenceTimers, cleanupMedia, clearSilenceTimers])

  const triggerBargeIn = useCallback(() => {
    // Grace window avoids echo right as Aria starts speaking
    const sinceStart = performance.now() - speakingStartedAtRef.current
    if (isSpeakingRef.current && sinceStart < 380) return

    if (isSpeakingRef.current) {
      playerRef.current?.stop()
      wsRef.current?.send(JSON.stringify({ type: 'barge_in' }))
      setTranscript((prev) => {
        const copy = [...prev]
        for (let i = copy.length - 1; i >= 0; i--) {
          if (copy[i].speaker === 'aria') {
            copy[i] = { ...copy[i], interrupted: true }
            break
          }
        }
        return copy
      })
      setCallState('listening')
    }
  }, [])

  const recordFirstAudibleLatency = useCallback(() => {
    if (eosTimeRef.current == null) return
    const ms = Math.round(performance.now() - eosTimeRef.current)
    eosTimeRef.current = null
    if (ms > 0 && ms < 60000) {
      latenciesRef.current.push(ms)
      setLastLatencyMs(ms)
      const avg = Math.round(latenciesRef.current.reduce((a, b) => a + b, 0) / latenciesRef.current.length)
      setAvgLatencyMs(avg)
      setTranscript((prev) => {
        const copy = [...prev]
        for (let i = copy.length - 1; i >= 0; i--) {
          if (copy[i].speaker === 'aria') {
            copy[i] = { ...copy[i], latency_ms: ms }
            break
          }
        }
        return copy
      })
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ type: 'client_latency', latency_ms: ms }))
      }
    }
  }, [])

  const speakResponse = useCallback(
    async (
      sentences: string[],
      language: string,
      opts?: { ttsProvider?: string; audioBase64?: string | null; fallbackReason?: string | null },
    ) => {
      if (opts?.fallbackReason) {
        setTtsNotice(opts.fallbackReason)
      }
      const player = playerRef.current
      if (!player) return

      if (opts?.ttsProvider === 'sarvam' && opts.audioBase64) {
        await player.playBase64Audio(opts.audioBase64, 'audio/wav', recordFirstAudibleLatency)
        return
      }

      await player.speakSentences(sentences, {
        voiceId: settingsRef.current.voice_id,
        language,
        speed: settingsRef.current.speed,
        allVoices: voicesRef.current,
        onFirstAudio: recordFirstAudibleLatency,
      })
    },
    [recordFirstAudibleLatency],
  )

  const startCall = useCallback(async () => {
    setError(null)
    setTtsNotice(null)
    setEndedSummary(null)
    setTranscript([])
    setToolLogs([])
    setHandoff(null)
    setPolicyWarnings([])
    setLastLatencyMs(null)
    setAvgLatencyMs(null)
    setElapsedSeconds(0)
    latenciesRef.current = []
    checkinSentRef.current = false
    eosTimeRef.current = null
    setCallState('connecting')

    const wsCreds = getStoredWorkspace()
    if (!wsCreds) {
      setError('Workspace session not initialized. Please refresh the page.')
      setCallState('error')
      return
    }

    // 1. Request microphone permission with echo cancellation + noise suppression
    let stream: MediaStream
    try {
      if (!navigator.mediaDevices?.getUserMedia) {
        throw new Error('UNSUPPORTED_MIC')
      }
      stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
          channelCount: 1,
        },
      })
    } catch (err) {
      const name = err instanceof DOMException ? err.name : ''
      if (name === 'NotAllowedError' || name === 'PermissionDeniedError') {
        setError('Microphone access was denied. Please allow microphone permission in Chrome (click the lock/tune icon in the address bar) and start the call again.')
      } else if (name === 'NotFoundError') {
        setError('No microphone was found on this device. Connect a microphone or use the text input fallback below to test Aria.')
      } else {
        setError('Could not access the microphone. Ensure you are on HTTPS or localhost and try again.')
      }
      setCallState('error')
      return
    }

    streamRef.current = stream
    setMicActive(true)

    // 2. Open WebSocket to backend
    const ws = new WebSocket(`${getWsBaseUrl()}/ws/voice`)
    wsRef.current = ws

    ws.onopen = () => {
      ws.send(
        JSON.stringify({
          type: 'init',
          workspace_id: wsCreds.id,
          workspace_token: wsCreds.token,
        }),
      )
      pingRef.current = window.setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: 'ping' }))
        }
      }, 25000)
    }

    ws.onmessage = (event) => {
      let msg: Record<string, unknown>
      try {
        msg = JSON.parse(event.data)
      } catch {
        return
      }

      switch (msg.type) {
        case 'session_ready': {
          callActiveRef.current = true
          setCallId(String(msg.call_id))
          if (Array.isArray(msg.policy_warnings)) {
            setPolicyWarnings(msg.policy_warnings as string[])
          }
          const greeting = String(msg.greeting || '')
          setTranscript([
            {
              speaker: 'aria',
              text: greeting,
              timestamp: new Date().toISOString(),
              language: settingsRef.current.language === 'Auto-detect' ? 'English' : settingsRef.current.language,
            },
          ])

          // Start call timer
          timerRef.current = window.setInterval(() => {
            setElapsedSeconds((s) => s + 1)
          }, 1000)

          // Start VAD (Silero with RMS fallback)
          void startVoiceActivityDetector(stream, {
            onSpeechStart: () => {
              checkinSentRef.current = false
              clearSilenceTimers()
              triggerBargeIn()
            },
            onSpeechEnd: async (audio16k) => {
              if (!callActiveRef.current || ws.readyState !== WebSocket.OPEN) return
              clearSilenceTimers()
              eosTimeRef.current = performance.now()
              const wav = encodeWavFromFloat32(audio16k, 16000)
              const b64 = await blobToBase64(wav)
              ws.send(
                JSON.stringify({
                  type: 'audio_turn',
                  audio_base64: b64,
                  mime_type: 'audio/wav',
                }),
              )
            },
            onLevelChange: (rms) => {
              setAudioLevel((prev) => prev * 0.65 + Math.min(1, rms * 6) * 0.35)
            },
            onEngineReady: (engine) => setVadEngine(engine),
            onError: (message) => setError(message),
          })

          setCallState('speaking')
          void speakResponse([greeting], settingsRef.current.language)
          break
        }

        case 'state': {
          const st = String(msg.state) as CallState
          if (callActiveRef.current && ['listening', 'thinking', 'speaking', 'ended'].includes(st)) {
            setCallState(st)
          }
          break
        }

        case 'transcript': {
          setTranscript((prev) => [
            ...prev,
            {
              speaker: (msg.speaker as 'customer' | 'aria' | 'system') || 'customer',
              text: String(msg.text || ''),
              timestamp: String(msg.timestamp || new Date().toISOString()),
              language: msg.language ? String(msg.language) : undefined,
            },
          ])
          break
        }

        case 'tool_event': {
          if (msg.event) {
            setToolLogs((prev) => [...prev, msg.event as ToolLogEntry])
          }
          break
        }

        case 'order_updated': {
          if (msg.order_id && msg.status) {
            onOrderUpdated?.(String(msg.order_id), String(msg.status))
          }
          break
        }

        case 'handoff': {
          if (msg.handoff) {
            setHandoff(msg.handoff as HandoffDetails)
          }
          break
        }

        case 'policy_warning': {
          if (Array.isArray(msg.warnings)) {
            setPolicyWarnings(msg.warnings as string[])
          }
          break
        }

        case 'aria_response': {
          const text = String(msg.text || '')
          const sentences = Array.isArray(msg.sentences) && msg.sentences.length ? (msg.sentences as string[]) : [text]
          const language = String(msg.language || 'English')
          setTranscript((prev) => [
            ...prev,
            {
              speaker: 'aria',
              text,
              timestamp: String(msg.timestamp || new Date().toISOString()),
              language,
              latency_ms: typeof msg.server_latency_ms === 'number' ? msg.server_latency_ms : null,
              model: msg.model ? String(msg.model) : undefined,
            },
          ])
          setCallState('speaking')
          void speakResponse(sentences, language, {
            ttsProvider: msg.tts_provider ? String(msg.tts_provider) : 'browser',
            audioBase64: msg.tts_audio_base64 ? String(msg.tts_audio_base64) : null,
            fallbackReason: msg.tts_fallback_reason ? String(msg.tts_fallback_reason) : null,
          })
          break
        }

        case 'aria_prompt': {
          const text = String(msg.text || '')
          const language = String(msg.language || 'English')
          setTranscript((prev) => [
            ...prev,
            {
              speaker: 'aria',
              text,
              timestamp: new Date().toISOString(),
              language,
            },
          ])
          setCallState('speaking')
          void speakResponse([text], language)
          break
        }

        case 'force_end': {
          const text = String(msg.text || '')
          setTranscript((prev) => [
            ...prev,
            {
              speaker: 'aria',
              text,
              timestamp: new Date().toISOString(),
            },
          ])
          if (msg.summary && typeof msg.summary === 'object') {
            setEndedSummary(msg.summary as Record<string, unknown>)
            const savedId = (msg.summary as Record<string, unknown>).call_id
            if (savedId) onCallSaved?.(String(savedId))
          }
          void speakResponse([text], settingsRef.current.language).finally(() => {
            cleanupMedia()
            setCallState('ended')
            ws.close()
          })
          break
        }

        case 'call_ended': {
          if (msg.summary && typeof msg.summary === 'object') {
            setEndedSummary(msg.summary as Record<string, unknown>)
            const savedId = (msg.summary as Record<string, unknown>).call_id
            if (savedId) onCallSaved?.(String(savedId))
          }
          cleanupMedia()
          setCallState('ended')
          ws.close()
          break
        }

        case 'error': {
          setError(String(msg.message || 'An error occurred during the call.'))
          if (msg.fatal) {
            cleanupMedia()
            setCallState('error')
          } else {
            armSilenceTimers()
          }
          break
        }

        default:
          break
      }
    }

    ws.onerror = () => {
      if (callActiveRef.current || callState === 'connecting') {
        setError('WebSocket connection to the voice backend failed. Verify the backend server is running and reachable.')
      }
      cleanupMedia()
      setCallState('error')
    }

    ws.onclose = () => {
      if (callActiveRef.current) {
        cleanupMedia()
        setCallState('ended')
      }
    }
  }, [armSilenceTimers, callState, cleanupMedia, clearSilenceTimers, onCallSaved, onOrderUpdated, speakResponse, triggerBargeIn])

  const endCall = useCallback(() => {
    playerRef.current?.stop()
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'end_call', reason: 'completed' }))
    } else {
      cleanupMedia()
      setCallState('ended')
    }
  }, [cleanupMedia])

  const pushLiveSettings = useCallback((next: VoiceSettings) => {
    settingsRef.current = next
    if (wsRef.current?.readyState === WebSocket.OPEN && callActiveRef.current) {
      wsRef.current.send(
        JSON.stringify({
          type: 'settings_update',
          settings: {
            speed: next.speed,
            tone: next.tone,
            voice_id: next.voice_id,
            voice_label: next.voice_label,
            language: next.language,
            reply_length: next.reply_length,
            custom_instructions: next.custom_instructions,
            silence_checkin_seconds: next.silence_checkin_seconds,
            silence_end_seconds: next.silence_end_seconds,
          },
        }),
      )
    }
  }, [])

  const sendTextTurn = useCallback(
    (text: string) => {
      const cleaned = text.trim()
      if (!cleaned || !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return
      checkinSentRef.current = false
      clearSilenceTimers()
      triggerBargeIn()
      eosTimeRef.current = performance.now()
      wsRef.current.send(JSON.stringify({ type: 'text_turn', text: cleaned }))
    },
    [clearSilenceTimers, triggerBargeIn],
  )

  return {
    callState,
    callId,
    transcript,
    toolLogs,
    handoff,
    lastLatencyMs,
    avgLatencyMs,
    audioLevel,
    micActive,
    speakerActive,
    vadEngine,
    elapsedSeconds,
    error,
    policyWarnings,
    ttsNotice,
    endedSummary,
    startCall,
    endCall,
    pushLiveSettings,
    sendTextTurn,
    triggerBargeIn,
    clearError: () => setError(null),
  }
}
