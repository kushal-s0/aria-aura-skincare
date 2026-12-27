import { useEffect, useRef } from 'react'
import type { CallState } from '@/types'

interface AudioWaveformProps {
  callState: CallState
  audioLevel: number
  speakerActive: boolean
}

export function AudioWaveform({ callState, audioLevel, speakerActive }: AudioWaveformProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const levelRef = useRef(audioLevel)
  const stateRef = useRef(callState)
  const speakerRef = useRef(speakerActive)

  levelRef.current = audioLevel
  stateRef.current = callState
  speakerRef.current = speakerActive

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    let frame = 0
    let raf = 0

    const draw = () => {
      frame += 0.08
      const dpr = window.devicePixelRatio || 1
      const width = canvas.clientWidth
      const height = canvas.clientHeight
      if (canvas.width !== Math.floor(width * dpr) || canvas.height !== Math.floor(height * dpr)) {
        canvas.width = Math.floor(width * dpr)
        canvas.height = Math.floor(height * dpr)
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      ctx.clearRect(0, 0, width, height)

      const bars = 36
      const gap = 4
      const barWidth = Math.max(3, (width - gap * (bars - 1)) / bars)
      const midY = height / 2
      const st = stateRef.current
      const amp = Math.max(0.05, levelRef.current)

      let color = '#B8C9C0'
      if (st === 'listening') color = '#466859'
      else if (st === 'speaking' || speakerRef.current) color = '#2F6F5E'
      else if (st === 'thinking' || st === 'connecting') color = '#C48A3B'
      else if (st === 'error') color = '#DC2626'

      for (let i = 0; i < bars; i++) {
        const norm = (i / (bars - 1)) * 2 - 1 // -1..1
        const envelope = Math.max(0.18, 1 - norm * norm)
        let h = 4

        if (st === 'listening') {
          h = 5 + amp * height * 0.85 * envelope * (0.65 + 0.35 * Math.sin(frame * 2.2 + i * 0.55))
        } else if (st === 'speaking' || speakerRef.current) {
          h = 8 + height * 0.48 * envelope * (0.45 + 0.55 * Math.abs(Math.sin(frame * 1.9 + i * 0.45)))
        } else if (st === 'thinking' || st === 'connecting') {
          h = 5 + height * 0.22 * envelope * (0.5 + 0.5 * Math.sin(frame * 1.5 + i * 0.35))
        } else {
          h = 4
        }

        h = Math.min(height - 6, Math.max(4, h))
        const x = i * (barWidth + gap)
        const y = midY - h / 2
        ctx.fillStyle = color
        ctx.beginPath()
        ctx.roundRect(x, y, barWidth, h, 999)
        ctx.fill()
      }

      raf = requestAnimationFrame(draw)
    }

    raf = requestAnimationFrame(draw)
    return () => cancelAnimationFrame(raf)
  }, [])

  return (
    <canvas
      ref={canvasRef}
      className="h-20 w-full rounded-xl bg-sage-50/70 px-3"
      aria-label={`Audio waveform showing ${callState} state`}
    />
  )
}
