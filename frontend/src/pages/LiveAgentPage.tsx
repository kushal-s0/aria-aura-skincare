import { useEffect, useRef, useState } from 'react'
import {
  Phone,
  PhoneOff,
  Mic,
  MicOff,
  Volume2,
  VolumeX,
  Clock,
  Zap,
  Wrench,
  Send,
  AlertTriangle,
  Sliders,
  CheckCircle2,
  XCircle,
  Hand,
  Sparkles,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { AudioWaveform } from '@/components/AudioWaveform'
import { HandoffCard } from '@/components/HandoffCard'
import { DemoOrdersHelper } from '@/components/DemoOrdersHelper'
import { VoiceControlPanel } from '@/components/VoiceControlPanel'
import { formatDuration, formatLatency, formatTime } from '@/lib/utils'
import type {
  CallState,
  HandoffDetails,
  OrderRecord,
  ProviderStatus,
  ToolLogEntry,
  TranscriptEntry,
  VoiceOption,
  VoiceSettings,
} from '@/types'

interface LiveAgentPageProps {
  providers: ProviderStatus | null
  orders: OrderRecord[]
  settings: VoiceSettings
  voiceOptions: VoiceOption[]
  browserVoices: SpeechSynthesisVoice[]
  callState: CallState
  callId: string | null
  transcript: TranscriptEntry[]
  toolLogs: ToolLogEntry[]
  handoff: HandoffDetails | null
  lastLatencyMs: number | null
  avgLatencyMs: number | null
  audioLevel: number
  micActive: boolean
  speakerActive: boolean
  vadEngine: 'silero-vad' | 'energy-vad' | null
  elapsedSeconds: number
  error: string | null
  policyWarnings: string[]
  ttsNotice: string | null
  endedSummary: Record<string, unknown> | null
  onStartCall: () => void
  onEndCall: () => void
  onSendText: (text: string) => void
  onBargeIn: () => void
  onSaveSettings: (next: VoiceSettings) => Promise<VoiceSettings>
  onResetSettings: () => Promise<VoiceSettings>
  onLiveSettingsChange: (next: VoiceSettings) => void
  onClearError: () => void
}

const STATE_META: Record<CallState, { label: string; color: string; desc: string }> = {
  idle: { label: 'Ready', color: 'bg-sage-100 text-sage-800 border-sage-200', desc: 'Click Start Call to begin hands-free voice support.' },
  connecting: { label: 'Connecting', color: 'bg-amber-50 text-amber-800 border-amber-200', desc: 'Initializing microphone and secure voice session...' },
  listening: { label: 'Listening', color: 'bg-emerald-50 text-emerald-800 border-emerald-200', desc: 'Speak naturally — English, Hindi, or Hinglish.' },
  thinking: { label: 'Thinking', color: 'bg-amber-50 text-amber-800 border-amber-200', desc: 'Checking policies and order records...' },
  speaking: { label: 'Speaking', color: 'bg-sky-50 text-sky-800 border-sky-200', desc: 'Aria is speaking. Start talking anytime to interrupt.' },
  ended: { label: 'Ended', color: 'bg-slate-100 text-slate-700 border-slate-200', desc: 'Call saved to Call History and Manager Dashboard.' },
  error: { label: 'Attention Needed', color: 'bg-rose-50 text-rose-800 border-rose-200', desc: 'See error banner below for actionable steps.' },
}

export function LiveAgentPage({
  providers,
  orders,
  settings,
  voiceOptions,
  browserVoices,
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
  onStartCall,
  onEndCall,
  onSendText,
  onBargeIn,
  onSaveSettings,
  onResetSettings,
  onLiveSettingsChange,
  onClearError,
}: LiveAgentPageProps) {
  const [textInput, setTextInput] = useState('')
  const [showControls, setShowControls] = useState(true)
  const scrollEndRef = useRef<HTMLDivElement | null>(null)

  const isCallActive = ['connecting', 'listening', 'thinking', 'speaking'].includes(callState)
  const stateInfo = STATE_META[callState]

  useEffect(() => {
    scrollEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [transcript.length])

  const handleTextSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!textInput.trim() || !isCallActive) return
    onSendText(textInput)
    setTextInput('')
  }

  return (
    <div className="space-y-5">
      {providers && !providers.llm_configured && (
        <div className="flex items-start gap-3 rounded-xl border border-amber-300 bg-amber-50 p-4 text-xs text-amber-950">
          <AlertTriangle className="h-4 w-4 shrink-0 text-amber-700 mt-0.5" />
          <div>
            <p className="font-semibold">Groq API Key Required for Live AI Responses</p>
            <p className="mt-0.5 text-amber-900">
              Add your free Groq API key as <code className="rounded bg-white px-1 py-0.5 font-mono">GROQ_API_KEY</code> in{' '}
              <code className="rounded bg-white px-1 py-0.5 font-mono">backend/.env</code> (no credit card needed at console.groq.com) and restart the backend.
            </p>
          </div>
        </div>
      )}

      {error && (
        <div className="flex items-start justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-900">
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="h-4 w-4 shrink-0 text-rose-600 mt-0.5" />
            <span>{error}</span>
          </div>
          <button type="button" onClick={onClearError} className="text-rose-700 hover:underline font-medium shrink-0">
            Dismiss
          </button>
        </div>
      )}

      {ttsNotice && (
        <div className="rounded-xl border border-sky-200 bg-sky-50 px-4 py-2.5 text-xs text-sky-900">
          <strong>TTS Fallback Notice:</strong> {ttsNotice}
        </div>
      )}

      {policyWarnings.length > 0 && (
        <div className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs text-amber-900">
          <strong>Brand Policy Guardrail Active:</strong> {policyWarnings.join(' ')}
        </div>
      )}

      <div className="grid gap-5 xl:grid-cols-12">
        {/* Left/Center Main Workspace */}
        <div className="space-y-5 xl:col-span-8">
          {/* Call Control Hero Card */}
          <Card className="overflow-hidden">
            <div className="bg-gradient-to-br from-sage-50 via-white to-cream-50 p-5 sm:p-6">
              <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex items-center gap-3.5">
                  <div className="relative flex h-14 w-14 items-center justify-center rounded-2xl bg-sage-600 text-white shadow-sm">
                    <Sparkles className="h-7 w-7" />
                    {isCallActive && (
                      <span className="absolute -bottom-1 -right-1 flex h-4 w-4 items-center justify-center rounded-full bg-white">
                        <span className="h-2.5 w-2.5 rounded-full bg-emerald-500 animate-pulse" />
                      </span>
                    )}
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-xl font-bold tracking-tight text-foreground">Aria</h2>
                      <Badge className={stateInfo.color}>{stateInfo.label}</Badge>
                      {callId && <Badge variant="outline" className="font-mono text-[10px]">{callId}</Badge>}
                    </div>
                    <p className="text-xs text-muted-foreground mt-0.5">{stateInfo.desc}</p>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  {!isCallActive ? (
                    <Button size="lg" onClick={onStartCall} className="w-full sm:w-auto">
                      <Phone className="h-4 w-4" />
                      Start Call
                    </Button>
                  ) : (
                    <>
                      {callState === 'speaking' && (
                        <Button variant="outline" size="lg" onClick={onBargeIn} title="Interrupt Aria">
                          <Hand className="h-4 w-4" />
                          Interrupt
                        </Button>
                      )}
                      <Button variant="destructive" size="lg" onClick={onEndCall} className="w-full sm:w-auto">
                        <PhoneOff className="h-4 w-4" />
                        End Call
                      </Button>
                    </>
                  )}
                </div>
              </div>

              <div className="mt-5">
                <AudioWaveform callState={callState} audioLevel={audioLevel} speakerActive={speakerActive} />
              </div>

              {/* Real-time status strip */}
              <div className="mt-4 grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                <div className="flex items-center gap-2 rounded-lg border border-border bg-white px-3 py-2 text-xs">
                  {micActive ? <Mic className="h-4 w-4 text-emerald-600" /> : <MicOff className="h-4 w-4 text-slate-400" />}
                  <div>
                    <div className="text-[10px] text-muted-foreground">Microphone</div>
                    <div className="font-medium">{micActive ? (vadEngine === 'silero-vad' ? 'Silero VAD' : 'Active') : 'Off'}</div>
                  </div>
                </div>
                <div className="flex items-center gap-2 rounded-lg border border-border bg-white px-3 py-2 text-xs">
                  {speakerActive ? <Volume2 className="h-4 w-4 text-sky-600" /> : <VolumeX className="h-4 w-4 text-slate-400" />}
                  <div>
                    <div className="text-[10px] text-muted-foreground">Speaker</div>
                    <div className="font-medium">{speakerActive ? 'Speaking' : 'Standby'}</div>
                  </div>
                </div>
                <div className="flex items-center gap-2 rounded-lg border border-border bg-white px-3 py-2 text-xs">
                  <Clock className="h-4 w-4 text-sage-600" />
                  <div>
                    <div className="text-[10px] text-muted-foreground">Call Timer</div>
                    <div className="font-mono font-semibold">{formatDuration(elapsedSeconds)}</div>
                  </div>
                </div>
                <div className="flex items-center gap-2 rounded-lg border border-border bg-white px-3 py-2 text-xs">
                  <Zap className="h-4 w-4 text-amber-600" />
                  <div>
                    <div className="text-[10px] text-muted-foreground">Last / Avg Latency</div>
                    <div className="font-mono font-semibold">
                      {formatLatency(lastLatencyMs)} <span className="text-muted-foreground font-normal">/ {formatLatency(avgLatencyMs)}</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </Card>

          {/* Human Handoff Card when triggered */}
          {handoff && <HandoffCard handoff={handoff} />}

          {/* Ended Call Summary Banner */}
          {callState === 'ended' && endedSummary && (
            <Card className="border-sage-200 bg-sage-50/70">
              <CardContent className="p-4 flex flex-col gap-1.5 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-sage-900">
                    Call {String(endedSummary.call_id)} Saved
                  </span>
                  <Badge className="bg-white border-sage-300 text-sage-800">
                    {String(endedSummary.resolution_status)}
                  </Badge>
                </div>
                <p className="text-sage-800">{String(endedSummary.call_summary)}</p>
              </CardContent>
            </Card>
          )}

          {/* Live Transcript */}
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <div>
                <CardTitle>Live Conversation Transcript</CardTitle>
                <CardDescription>Phone verification digits are automatically redacted in persisted records.</CardDescription>
              </div>
              <Badge variant="muted">{transcript.length} messages</Badge>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="h-80 overflow-y-auto rounded-lg border border-border bg-cream-50/60 p-3 space-y-2.5">
                {transcript.length === 0 ? (
                  <div className="flex h-full flex-col items-center justify-center text-center text-xs text-muted-foreground">
                    <Phone className="h-8 w-8 text-sage-300 mb-2" />
                    <p className="font-medium text-foreground">No active conversation yet</p>
                    <p className="mt-0.5 max-w-xs">
                      Click <strong>Start Call</strong> above. Try asking about ORD-101, cancelling ORD-103, returning ORD-102/ORD-104, or damaged ORD-106.
                    </p>
                  </div>
                ) : (
                  transcript.map((entry, idx) => {
                    const isAria = entry.speaker === 'aria'
                    const isCustomer = entry.speaker === 'customer'
                    return (
                      <div key={idx} className={`flex flex-col ${isCustomer ? 'items-end' : 'items-start'}`}>
                        <div className="mb-0.5 flex items-center gap-1.5 text-[10px] text-muted-foreground">
                          <span className="font-semibold uppercase tracking-wide">
                            {isAria ? 'Aria' : isCustomer ? 'Customer' : 'System'}
                          </span>
                          <span>{formatTime(entry.timestamp)}</span>
                          {entry.language && <span className="rounded bg-white px-1 border border-border">{entry.language}</span>}
                          {entry.latency_ms != null && (
                            <span className="font-mono text-sage-700">{formatLatency(entry.latency_ms)}</span>
                          )}
                          {entry.interrupted && (
                            <span className="text-amber-700 font-medium">(interrupted)</span>
                          )}
                        </div>
                        <div
                          className={`max-w-[85%] rounded-2xl px-3.5 py-2 text-sm leading-relaxed ${
                            isCustomer
                              ? 'bg-sage-600 text-white rounded-br-sm'
                              : isAria
                                ? 'bg-white border border-border text-foreground rounded-bl-sm shadow-sm'
                                : 'bg-amber-50 border border-amber-200 text-amber-900 text-xs'
                          }`}
                        >
                          {entry.text}
                        </div>
                      </div>
                    )
                  })
                )}
                <div ref={scrollEndRef} />
              </div>

              {/* Accessibility / Keyboard Text Turn Fallback during Active Call */}
              <form onSubmit={handleTextSubmit} className="flex items-center gap-2">
                <Input
                  value={textInput}
                  onChange={(e) => setTextInput(e.target.value)}
                  disabled={!isCallActive}
                  placeholder={
                    isCallActive
                      ? 'Optional keyboard fallback (type a message to Aria while on call)...'
                      : 'Start a call to speak continuously or use keyboard fallback'
                  }
                  aria-label="Optional text message to Aria"
                />
                <Button type="submit" variant="secondary" disabled={!isCallActive || !textInput.trim()}>
                  <Send className="h-4 w-4" />
                  Send
                </Button>
              </form>
            </CardContent>
          </Card>

          {/* Test Helper */}
          <DemoOrdersHelper orders={orders} />
        </div>

        {/* Right Side Panel: Live Tool Execution + Active Voice Controls */}
        <div className="space-y-5 xl:col-span-4">
          {/* Live Tool Execution */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="flex items-center gap-2 text-sm">
                <Wrench className="h-4 w-4 text-sage-600" />
                Live Tool Execution
              </CardTitle>
              <CardDescription>Real backend tool calls enforced with server-side state.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2 max-h-64 overflow-y-auto">
              {toolLogs.length === 0 ? (
                <p className="text-xs text-muted-foreground py-3 text-center">
                  No tool calls yet in this session.
                </p>
              ) : (
                toolLogs.map((log, i) => (
                  <div key={i} className="rounded-lg border border-border bg-cream-50 p-2.5 text-[11px] space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-sage-800">{log.tool_name}</span>
                      <span className="inline-flex items-center gap-1">
                        {log.success ? (
                          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                        ) : (
                          <XCircle className="h-3.5 w-3.5 text-rose-500" />
                        )}
                        <span className="font-mono text-[10px] text-muted-foreground">{Math.round(log.duration_ms)}ms</span>
                      </span>
                    </div>
                    <pre className="overflow-x-auto rounded bg-white p-1.5 font-mono text-[10px] text-slate-700 border border-border/60">
                      {JSON.stringify(log.arguments, null, 2)}
                    </pre>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          {/* Compact Live Voice Control Panel */}
          <Card>
            <CardHeader className="pb-2">
              <button
                type="button"
                onClick={() => setShowControls((v) => !v)}
                className="flex w-full items-center justify-between text-left"
              >
                <CardTitle className="flex items-center gap-2 text-sm">
                  <Sliders className="h-4 w-4 text-sage-600" />
                  Voice Controls
                </CardTitle>
                <span className="text-xs text-sage-700 font-medium">{showControls ? 'Hide' : 'Show'}</span>
              </button>
              <CardDescription>Speed, tone, voice &amp; custom instructions apply live.</CardDescription>
            </CardHeader>
            {showControls && (
              <CardContent>
                <VoiceControlPanel
                  settings={settings}
                  voiceOptions={voiceOptions}
                  browserVoices={browserVoices}
                  isCallActive={isCallActive}
                  compact
                  onSave={onSaveSettings}
                  onReset={onResetSettings}
                  onLiveChange={onLiveSettingsChange}
                />
              </CardContent>
            )}
          </Card>
        </div>
      </div>
    </div>
  )
}
