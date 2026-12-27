import { computeRms, resampleTo16k } from '@/lib/audio'

export interface VadCallbacks {
  onSpeechStart: () => void
  onSpeechEnd: (audio16k: Float32Array) => void
  onLevelChange: (rms: number) => void
  onEngineReady: (engine: 'silero-vad' | 'energy-vad') => void
  onError: (message: string) => void
}

export interface VadController {
  stop: () => void
  pause: () => void
  resume: () => void
  engine: 'silero-vad' | 'energy-vad'
}

/**
 * Starts real Silero VAD (@ricky0123/vad-web) in the browser using echo-cancelled microphone input.
 * Automatically falls back to a noise-gated Web Audio RMS energy VAD if ONNX/WASM assets
 * cannot be fetched (e.g., strict corporate firewall).
 */
export async function startVoiceActivityDetector(
  stream: MediaStream,
  callbacks: VadCallbacks,
): Promise<VadController> {
  // Audio analyser for live waveform amplitude + noise-gated energy monitoring
  const audioCtx = new AudioContext()
  const source = audioCtx.createMediaStreamSource(stream)
  const analyser = audioCtx.createAnalyser()
  analyser.fftSize = 512
  source.connect(analyser)
  const timeData = new Float32Array(analyser.fftSize)
  let stopped = false
  let paused = false

  const levelLoop = () => {
    if (stopped) return
    analyser.getFloatTimeDomainData(timeData)
    const rms = computeRms(timeData)
    callbacks.onLevelChange(rms)
    requestAnimationFrame(levelLoop)
  }
  requestAnimationFrame(levelLoop)

  // Try Silero VAD first (accurate neural speech detection, ignores background noise well)
  try {
    const vadModule = await import('@ricky0123/vad-web')
    const micVad = await vadModule.MicVAD.new({
      getStream: async () => stream,
      pauseStream: async () => {
        // Keep stream owned by parent call controller
      },
      resumeStream: async () => stream,
      baseAssetPath: 'https://cdn.jsdelivr.net/npm/@ricky0123/vad-web@0.0.30/dist/',
      onnxWASMBasePath: 'https://cdn.jsdelivr.net/npm/onnxruntime-web@1.22.0/dist/',
      positiveSpeechThreshold: 0.65, // slightly stricter to reject background fan/chatter
      negativeSpeechThreshold: 0.42,
      minSpeechMs: 260,
      preSpeechPadMs: 280,
      redemptionMs: 750, // crisp end-of-speech (~0.75s) for low latency
      onSpeechStart: () => {
        if (!paused && !stopped) callbacks.onSpeechStart()
      },
      onSpeechEnd: (audio: Float32Array) => {
        if (!paused && !stopped && audio.length > 2400) {
          callbacks.onSpeechEnd(audio)
        }
      },
      onVADMisfire: () => {
        // Ignore tiny clicks/noise bursts
      },
    })
    micVad.start()
    callbacks.onEngineReady('silero-vad')

    return {
      engine: 'silero-vad',
      pause: () => {
        paused = true
      },
      resume: () => {
        paused = false
      },
      stop: () => {
        stopped = true
        try {
          micVad.destroy()
        } catch {
          // ignore
        }
        try {
          source.disconnect()
          void audioCtx.close()
        } catch {
          // ignore
        }
      },
    }
  } catch (err) {
    console.warn('Silero VAD unavailable, using noise-gated energy VAD fallback:', err)
  }

  // Fallback: noise-gated Web Audio RMS energy VAD with ScriptProcessor
  const bufferSize = 4096
  const processor = audioCtx.createScriptProcessor(bufferSize, 1, 1)
  source.connect(processor)
  processor.connect(audioCtx.destination)

  let inSpeech = false
  let speechStartTs = 0
  let lastLoudTs = 0
  let noiseFloor = 0.012
  let chunks: Float32Array[] = []
  let consecutiveLoudFrames = 0

  processor.onaudioprocess = (ev) => {
    if (stopped || paused) return
    const input = ev.inputBuffer.getChannelData(0)
    const copy = new Float32Array(input)
    const rms = computeRms(copy)
    const now = performance.now()

    if (!inSpeech) {
      // Adaptive noise floor tracking
      noiseFloor = noiseFloor * 0.96 + Math.min(rms, 0.04) * 0.04
      const startThreshold = Math.max(0.032, noiseFloor * 3.0)
      if (rms > startThreshold) {
        consecutiveLoudFrames += 1
        chunks.push(copy)
        if (chunks.length > 4) chunks.shift()
        if (consecutiveLoudFrames >= 2) {
          inSpeech = true
          speechStartTs = now
          lastLoudTs = now
          callbacks.onSpeechStart()
        }
      } else {
        consecutiveLoudFrames = 0
        chunks.push(copy)
        if (chunks.length > 3) chunks.shift()
      }
    } else {
      chunks.push(copy)
      const keepThreshold = Math.max(0.02, noiseFloor * 2.1)
      if (rms > keepThreshold) {
        lastLoudTs = now
      }
      const silenceMs = now - lastLoudTs
      const totalMs = now - speechStartTs
      if (silenceMs >= 800 || totalMs >= 18000) {
        inSpeech = false
        consecutiveLoudFrames = 0
        if (totalMs >= 450) {
          const totalLen = chunks.reduce((acc, c) => acc + c.length, 0)
          const merged = new Float32Array(totalLen)
          let offset = 0
          for (const c of chunks) {
            merged.set(c, offset)
            offset += c.length
          }
          const resampled = resampleTo16k(merged, audioCtx.sampleRate)
          callbacks.onSpeechEnd(resampled)
        }
        chunks = []
      }
    }
  }

  callbacks.onEngineReady('energy-vad')

  return {
    engine: 'energy-vad',
    pause: () => {
      paused = true
      inSpeech = false
      chunks = []
    },
    resume: () => {
      paused = false
    },
    stop: () => {
      stopped = true
      try {
        processor.disconnect()
        source.disconnect()
        void audioCtx.close()
      } catch {
        // ignore
      }
    },
  }
}
