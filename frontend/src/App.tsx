import { useCallback, useState } from 'react'
import { AlertTriangle, RefreshCw } from 'lucide-react'
import { Layout } from '@/components/Layout'
import { LiveAgentPage } from '@/pages/LiveAgentPage'
import { DashboardPage } from '@/pages/DashboardPage'
import { CallHistoryPage } from '@/pages/CallHistoryPage'
import { DemoOrdersPage } from '@/pages/DemoOrdersPage'
import { VoiceSettingsPage } from '@/pages/VoiceSettingsPage'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { useWorkspace } from '@/hooks/useWorkspace'
import { useVoices } from '@/hooks/useVoices'
import { useVoiceCall } from '@/hooks/useVoiceCall'
import type { NavPage } from '@/types'

export default function App() {
  const [activePage, setActivePage] = useState<NavPage>('live')
  const [focusCallId, setFocusCallId] = useState<string | null>(null)

  const workspace = useWorkspace()
  const { browserVoices, voiceOptions } = useVoices(Boolean(workspace.providers?.sarvam_available))

  const handleOrderUpdated = useCallback(() => {
    void workspace.refreshOrders()
  }, [workspace])

  const voice = useVoiceCall({
    settings: workspace.settings,
    browserVoices,
    onOrderUpdated: handleOrderUpdated,
  })

  const isCallActive = ['connecting', 'listening', 'thinking', 'speaking'].includes(voice.callState)

  const handleOpenCall = useCallback((callId: string) => {
    setFocusCallId(callId)
    setActivePage('history')
  }, [])

  if (workspace.loading) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-background p-6 text-center space-y-3">
        <div className="h-10 w-10 rounded-full border-4 border-sage-200 border-t-sage-600 animate-spin" />
        <p className="text-sm font-medium text-foreground">Starting Aria — Aura Skincare Workspace</p>
        {workspace.coldStarting && (
          <p className="max-w-sm text-xs text-muted-foreground">
            Free-tier Render backend is waking from idle sleep (typically 30–60s). Thanks for your patience!
          </p>
        )}
      </div>
    )
  }

  if (workspace.error) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background p-6">
        <Card className="max-w-md w-full p-6 text-center space-y-4">
          <AlertTriangle className="mx-auto h-9 w-9 text-rose-500" />
          <h1 className="text-lg font-semibold text-foreground">Backend Connection Error</h1>
          <p className="text-xs text-muted-foreground">{workspace.error}</p>
          <Button onClick={() => void workspace.bootstrap()} className="w-full">
            <RefreshCw className="h-4 w-4" />
            Retry Connection
          </Button>
        </Card>
      </div>
    )
  }

  return (
    <Layout
      activePage={activePage}
      onNavigate={setActivePage}
      providers={workspace.providers}
      coldStarting={workspace.coldStarting}
      isCallActive={isCallActive}
    >
      {activePage === 'live' && (
        <LiveAgentPage
          providers={workspace.providers}
          orders={workspace.orders}
          settings={workspace.settings}
          voiceOptions={voiceOptions}
          browserVoices={browserVoices}
          callState={voice.callState}
          callId={voice.callId}
          transcript={voice.transcript}
          toolLogs={voice.toolLogs}
          handoff={voice.handoff}
          lastLatencyMs={voice.lastLatencyMs}
          avgLatencyMs={voice.avgLatencyMs}
          audioLevel={voice.audioLevel}
          micActive={voice.micActive}
          speakerActive={voice.speakerActive}
          vadEngine={voice.vadEngine}
          elapsedSeconds={voice.elapsedSeconds}
          error={voice.error}
          policyWarnings={voice.policyWarnings}
          ttsNotice={voice.ttsNotice}
          endedSummary={voice.endedSummary}
          onStartCall={() => void voice.startCall()}
          onEndCall={voice.endCall}
          onSendText={voice.sendTextTurn}
          onBargeIn={voice.triggerBargeIn}
          onSaveSettings={workspace.saveSettings}
          onResetSettings={workspace.resetSettings}
          onLiveSettingsChange={voice.pushLiveSettings}
          onClearError={voice.clearError}
        />
      )}

      {activePage === 'dashboard' && (
        <DashboardPage onNavigate={setActivePage} onOpenCall={handleOpenCall} />
      )}

      {activePage === 'history' && (
        <CallHistoryPage
          initialCallId={focusCallId}
          onClearInitialCall={() => setFocusCallId(null)}
        />
      )}

      {activePage === 'orders' && (
        <DemoOrdersPage
          orders={workspace.orders}
          isCallActive={isCallActive}
          onResetDemoOrders={workspace.resetDemoOrders}
        />
      )}

      {activePage === 'settings' && (
        <VoiceSettingsPage
          settings={workspace.settings}
          voiceOptions={voiceOptions}
          browserVoices={browserVoices}
          isCallActive={isCallActive}
          onSave={workspace.saveSettings}
          onReset={workspace.resetSettings}
          onLiveChange={voice.pushLiveSettings}
        />
      )}
    </Layout>
  )
}
