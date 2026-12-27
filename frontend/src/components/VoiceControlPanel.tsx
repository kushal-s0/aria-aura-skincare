import { useEffect, useState } from 'react'
import { Play, RotateCcw, Save, ShieldAlert, Volume2, CheckCircle2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Slider } from '@/components/ui/slider'
import { Textarea } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { resolveBrowserVoice } from '@/lib/tts'
import { api } from '@/lib/api'
import type { LanguageType, ReplyLengthType, ToneType, VoiceOption, VoiceSettings } from '@/types'

interface VoiceControlPanelProps {
  settings: VoiceSettings
  voiceOptions: VoiceOption[]
  browserVoices: SpeechSynthesisVoice[]
  isCallActive?: boolean
  compact?: boolean
  onSave: (next: VoiceSettings) => Promise<VoiceSettings>
  onReset: () => Promise<VoiceSettings>
  onLiveChange?: (next: VoiceSettings) => void
}

const TONES: ToneType[] = ['Friendly', 'Formal', 'Empathetic']
const LANGUAGES: LanguageType[] = ['Auto-detect', 'English', 'Hindi', 'Hinglish']
const LENGTHS: ReplyLengthType[] = ['Short', 'Detailed']

export function VoiceControlPanel({
  settings,
  voiceOptions,
  browserVoices,
  isCallActive = false,
  compact = false,
  onSave,
  onReset,
  onLiveChange,
}: VoiceControlPanelProps) {
  const [draft, setDraft] = useState<VoiceSettings>(settings)
  const [saving, setSaving] = useState(false)
  const [savedFlag, setSavedFlag] = useState(false)
  const [previewingId, setPreviewingId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setDraft(settings)
  }, [settings])

  const updateField = <K extends keyof VoiceSettings>(key: K, value: VoiceSettings[K]) => {
    const next = { ...draft, [key]: value }
    setDraft(next)
    setSavedFlag(false)
    // Apply immediately to active call (effective from Aria's next reply)
    onLiveChange?.(next)
  }

  const handleSave = async () => {
    setSaving(true)
    setError(null)
    try {
      const saved = await onSave(draft)
      setDraft(saved)
      setSavedFlag(true)
      onLiveChange?.(saved)
      window.setTimeout(() => setSavedFlag(false), 2500)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save settings.')
    } finally {
      setSaving(false)
    }
  }

  const handleReset = async () => {
    setSaving(true)
    setError(null)
    try {
      const reset = await onReset()
      setDraft(reset)
      onLiveChange?.(reset)
      setSavedFlag(true)
      window.setTimeout(() => setSavedFlag(false), 2000)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to reset settings.')
    } finally {
      setSaving(false)
    }
  }

  const previewVoice = async (opt: VoiceOption) => {
    setPreviewingId(opt.id)
    setError(null)
    const sampleText =
      draft.language === 'Hindi'
        ? 'नमस्ते, मैं आर्या हूँ ऑरा स्किनकेयर से। बताइए मैं आपकी क्या मदद कर सकती हूँ?'
        : draft.language === 'Hinglish'
          ? 'Hi! Main Aria hoon Aura Skincare se. Aaj main aapki order tracking mein help kar sakti hoon.'
          : 'Hi! I am Aria from Aura Skincare support. How can I help with your order today?'

    try {
      if (opt.provider === 'sarvam') {
        const res = await api.synthesizeBackendTTS({
          text: sampleText,
          language: draft.language,
          voice_id: opt.id,
          speed: draft.speed,
        })
        if (res.provider === 'sarvam' && res.audio_base64) {
          const audio = new Audio(`data:${res.mime_type || 'audio/wav'};base64,${res.audio_base64}`)
          audio.onended = () => setPreviewingId(null)
          audio.onerror = () => setPreviewingId(null)
          await audio.play()
          return
        }
      }
      if ('speechSynthesis' in window) {
        window.speechSynthesis.cancel()
        const utter = new SpeechSynthesisUtterance(sampleText)
        const resolved = resolveBrowserVoice(opt.id, sampleText, draft.language, browserVoices)
        if (resolved.voice) utter.voice = resolved.voice
        utter.lang = resolved.langTag
        utter.rate = Math.max(0.7, Math.min(1.3, draft.speed))
        utter.pitch = resolved.pitch
        utter.onend = () => setPreviewingId(null)
        utter.onerror = () => setPreviewingId(null)
        window.speechSynthesis.speak(utter)
      } else {
        setError('Browser Speech Synthesis is unavailable in this browser.')
        setPreviewingId(null)
      }
    } catch {
      setPreviewingId(null)
    }
  }

  return (
    <div className={compact ? 'space-y-4' : 'space-y-6'}>
      {isCallActive && (
        <div className="rounded-lg border border-sage-200 bg-sage-50 px-3 py-2 text-xs text-sage-800">
          Changes apply live from <strong>Aria&apos;s next reply</strong> during this active call.
        </div>
      )}

      {/* Voice Speed */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <Label htmlFor="voice-speed" className="text-xs font-semibold text-foreground">
            Voice Speed
          </Label>
          <Badge variant="outline" className="font-mono text-xs">
            {draft.speed.toFixed(2)}x
          </Badge>
        </div>
        <Slider
          id="voice-speed"
          min={0.7}
          max={1.3}
          step={0.05}
          value={[draft.speed]}
          onValueChange={([v]) => updateField('speed', Number(v.toFixed(2)))}
          aria-label="Voice speed slider"
        />
        <div className="flex justify-between text-[10px] text-muted-foreground">
          <span>0.7x Slower</span>
          <span>1.0x Normal</span>
          <span>1.3x Faster</span>
        </div>
      </div>

      {/* Tone */}
      <div className="space-y-2">
        <Label className="text-xs font-semibold text-foreground">Conversation Tone</Label>
        <div className="grid grid-cols-3 gap-2">
          {TONES.map((tone) => (
            <button
              key={tone}
              type="button"
              onClick={() => updateField('tone', tone)}
              className={`rounded-lg border px-2.5 py-2 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                draft.tone === tone
                  ? 'border-sage-600 bg-sage-600 text-white shadow-sm'
                  : 'border-border bg-white text-foreground hover:bg-sage-50'
              }`}
            >
              {tone}
            </button>
          ))}
        </div>
      </div>

      {/* Language & Reply Length */}
      <div className={compact ? 'space-y-4' : 'grid gap-5 sm:grid-cols-2'}>
        <div className="space-y-2">
          <Label htmlFor="voice-lang" className="text-xs font-semibold text-foreground">
            Language Mode
          </Label>
          <select
            id="voice-lang"
            value={draft.language}
            onChange={(e) => updateField('language', e.target.value as LanguageType)}
            className="flex h-10 w-full rounded-lg border border-input bg-white px-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {LANGUAGES.map((lang) => (
              <option key={lang} value={lang}>
                {lang}
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-2">
          <Label className="text-xs font-semibold text-foreground">Reply Length</Label>
          <div className="grid grid-cols-2 gap-2">
            {LENGTHS.map((len) => (
              <button
                key={len}
                type="button"
                onClick={() => updateField('reply_length', len)}
                className={`h-10 rounded-lg border px-3 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                  draft.reply_length === len
                    ? 'border-sage-600 bg-sage-600 text-white'
                    : 'border-border bg-white text-foreground hover:bg-sage-50'
                }`}
              >
                {len}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Voice Selection with Preview */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <Label className="text-xs font-semibold text-foreground">Voice Selection</Label>
          <span className="text-[10px] text-muted-foreground">Default: ₹0 Browser SpeechSynthesis</span>
        </div>
        <div className={`space-y-1.5 ${compact ? 'max-h-40 overflow-y-auto pr-1' : 'max-h-64 overflow-y-auto pr-1'}`}>
          {voiceOptions.map((opt) => {
            const selected = draft.voice_id === opt.id
            return (
              <div
                key={opt.id}
                className={`flex items-center justify-between gap-2 rounded-lg border px-3 py-2 text-xs transition-colors ${
                  selected ? 'border-sage-600 bg-sage-50' : 'border-border bg-white hover:bg-cream-50'
                }`}
              >
                <button
                  type="button"
                  onClick={() => {
                    const next = { ...draft, voice_id: opt.id, voice_label: opt.label }
                    setDraft(next)
                    setSavedFlag(false)
                    onLiveChange?.(next)
                  }}
                  className="flex flex-1 flex-col text-left focus-visible:outline-none"
                >
                  <span className="font-medium text-foreground flex items-center gap-1.5">
                    <Volume2 className={`h-3.5 w-3.5 ${selected ? 'text-sage-700' : 'text-muted-foreground'}`} />
                    {opt.label}
                  </span>
                  <span className="text-[10px] text-muted-foreground">
                    {opt.lang} · {opt.provider === 'sarvam' ? 'Sarvam AI (Optional Credits)' : 'Browser Voice (₹0)'}
                  </span>
                </button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => void previewVoice(opt)}
                  disabled={previewingId === opt.id}
                  className="shrink-0"
                >
                  <Play className="h-3 w-3" />
                  {previewingId === opt.id ? 'Playing' : 'Preview'}
                </Button>
              </div>
            )
          })}
        </div>
      </div>

      {/* Custom Instructions */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <Label htmlFor="custom-instructions" className="text-xs font-semibold text-foreground">
            Custom Manager Instructions
          </Label>
          <span className="text-[10px] text-muted-foreground">Brand policies always win</span>
        </div>
        <Textarea
          id="custom-instructions"
          rows={compact ? 2 : 4}
          value={draft.custom_instructions}
          onChange={(e) => updateField('custom_instructions', e.target.value)}
          placeholder="Example: Tell customers about this week's 10% discount on orders above ₹999."
        />
        {draft.policy_warnings && draft.policy_warnings.length > 0 && (
          <div className="rounded-lg border border-amber-300 bg-amber-50 p-2.5 text-[11px] text-amber-900 space-y-1">
            <div className="flex items-center gap-1.5 font-semibold">
              <ShieldAlert className="h-3.5 w-3.5" />
              Policy Guardrail Activated
            </div>
            {draft.policy_warnings.map((w, idx) => (
              <p key={idx}>• {w}</p>
            ))}
          </div>
        )}
      </div>

      {/* Silence thresholds (only in full view) */}
      {!compact && (
        <div className="grid gap-4 rounded-lg border border-border bg-cream-50 p-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <Label htmlFor="silence-checkin" className="text-xs font-semibold">
                Silence Check-in Threshold
              </Label>
              <span className="font-mono text-xs text-sage-800">{draft.silence_checkin_seconds}s</span>
            </div>
            <Slider
              id="silence-checkin"
              min={5}
              max={45}
              step={1}
              value={[draft.silence_checkin_seconds]}
              onValueChange={([v]) => {
                const nextEnd = Math.max(draft.silence_end_seconds, v + 5)
                setDraft({ ...draft, silence_checkin_seconds: v, silence_end_seconds: nextEnd })
                setSavedFlag(false)
              }}
            />
            <p className="text-[10px] text-muted-foreground">Applies from next call. Aria checks in once.</p>
          </div>
          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <Label htmlFor="silence-end" className="text-xs font-semibold">
                Silence Auto-End Threshold
              </Label>
              <span className="font-mono text-xs text-sage-800">{draft.silence_end_seconds}s</span>
            </div>
            <Slider
              id="silence-end"
              min={12}
              max={90}
              step={1}
              value={[draft.silence_end_seconds]}
              onValueChange={([v]) => {
                const safeEnd = Math.max(v, draft.silence_checkin_seconds + 3)
                updateField('silence_end_seconds', safeEnd)
              }}
            />
            <p className="text-[10px] text-muted-foreground">Applies from next call. Ends call politely if silent.</p>
          </div>
        </div>
      )}

      {error && (
        <p className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">{error}</p>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
        <Button type="button" variant="outline" size="sm" onClick={() => void handleReset()} disabled={saving}>
          <RotateCcw className="h-3.5 w-3.5" />
          Reset to Default
        </Button>
        <div className="flex items-center gap-2">
          {savedFlag && (
            <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Saved
            </span>
          )}
          <Button type="button" size="sm" onClick={() => void handleSave()} disabled={saving}>
            <Save className="h-3.5 w-3.5" />
            {saving ? 'Saving...' : 'Save Settings'}
          </Button>
        </div>
      </div>
    </div>
  )
}
