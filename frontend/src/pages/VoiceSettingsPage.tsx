import { ShieldCheck } from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { VoiceControlPanel } from '@/components/VoiceControlPanel'
import type { VoiceOption, VoiceSettings } from '@/types'

interface VoiceSettingsPageProps {
  settings: VoiceSettings
  voiceOptions: VoiceOption[]
  browserVoices: SpeechSynthesisVoice[]
  isCallActive: boolean
  onSave: (next: VoiceSettings) => Promise<VoiceSettings>
  onReset: () => Promise<VoiceSettings>
  onLiveChange: (next: VoiceSettings) => void
}

export function VoiceSettingsPage({
  settings,
  voiceOptions,
  browserVoices,
  isCallActive,
  onSave,
  onReset,
  onLiveChange,
}: VoiceSettingsPageProps) {
  return (
    <div className="grid gap-5 lg:grid-cols-12">
      <Card className="lg:col-span-8">
        <CardHeader>
          <CardTitle>Manager Voice &amp; Persona Controls</CardTitle>
          <CardDescription>
            Every setting affects Aria&apos;s real spoken audio, wording, or silence handling and persists in the database across refreshes.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <VoiceControlPanel
            settings={settings}
            voiceOptions={voiceOptions}
            browserVoices={browserVoices}
            isCallActive={isCallActive}
            onSave={onSave}
            onReset={onReset}
            onLiveChange={onLiveChange}
          />
        </CardContent>
      </Card>

      <Card className="lg:col-span-4 h-fit">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm">
            <ShieldCheck className="h-4 w-4 text-sage-600" />
            Authoritative Policy Hierarchy
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-xs text-muted-foreground">
          <div className="rounded-lg border border-border bg-cream-50 p-3 space-y-1">
            <div className="font-semibold text-foreground">Live During Active Calls</div>
            <p>Voice speed, tone, voice selection, language mode, reply length, and safe custom instructions apply from Aria&apos;s very next reply.</p>
          </div>
          <div className="rounded-lg border border-border bg-cream-50 p-3 space-y-1">
            <div className="font-semibold text-foreground">Applies From Next Call</div>
            <p>Silence check-in and silence auto-end thresholds are loaded when a new call session starts.</p>
          </div>
          <div className="rounded-lg border border-sage-200 bg-sage-50 p-3 space-y-1 text-sage-900">
            <div className="font-semibold">Policy Protection Enabled</div>
            <p>
              Brand policies (₹499 shipping, 7-day returns, 48h damage photos + human handoff, Processing-only cancellation, ₹2,500 COD limit, no medical advice) always override Custom Manager Instructions.
            </p>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
