import { useCallback, useEffect, useState } from 'react'
import { api } from '@/lib/api'
import type { OrderRecord, ProviderStatus, VoiceSettings } from '@/types'

const DEFAULT_SETTINGS: VoiceSettings = {
  speed: 1.0,
  tone: 'Friendly',
  voice_id: 'browser-auto-primary',
  voice_label: 'Aria Auto (Best EN/HI Browser Voice)',
  language: 'Auto-detect',
  reply_length: 'Short',
  custom_instructions: '',
  silence_checkin_seconds: 12,
  silence_end_seconds: 26,
  policy_warnings: [],
}

export function useWorkspace() {
  const [workspaceId, setWorkspaceId] = useState<string | null>(null)
  const [providers, setProviders] = useState<ProviderStatus | null>(null)
  const [orders, setOrders] = useState<OrderRecord[]>([])
  const [settings, setSettings] = useState<VoiceSettings>(DEFAULT_SETTINGS)
  const [loading, setLoading] = useState(true)
  const [coldStarting, setColdStarting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const refreshOrders = useCallback(async () => {
    try {
      const list = await api.getOrders()
      setOrders(list)
    } catch (err) {
      console.error('Failed to refresh orders', err)
    }
  }, [])

  const bootstrap = useCallback(async () => {
    setLoading(true)
    setError(null)
    const wakeTimer = window.setTimeout(() => setColdStarting(true), 3500)
    try {
      const ws = await api.bootstrapWorkspace()
      setWorkspaceId(ws.workspace_id)
      setProviders(ws.providers)
      const [orderList, voiceSettings] = await Promise.all([api.getOrders(), api.getSettings()])
      setOrders(orderList)
      setSettings(voiceSettings)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to connect to the backend service.')
    } finally {
      window.clearTimeout(wakeTimer)
      setColdStarting(false)
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void bootstrap()
  }, [bootstrap])

  const saveSettings = useCallback(async (next: VoiceSettings) => {
    const saved = await api.updateSettings({
      speed: next.speed,
      tone: next.tone,
      voice_id: next.voice_id,
      voice_label: next.voice_label,
      language: next.language,
      reply_length: next.reply_length,
      custom_instructions: next.custom_instructions,
      silence_checkin_seconds: next.silence_checkin_seconds,
      silence_end_seconds: next.silence_end_seconds,
    })
    setSettings(saved)
    return saved
  }, [])

  const resetSettings = useCallback(async () => {
    const reset = await api.resetSettings()
    setSettings(reset)
    return reset
  }, [])

  const resetDemoOrders = useCallback(async () => {
    const res = await api.resetDemoOrders()
    setOrders(res.orders)
    return res
  }, [])

  return {
    workspaceId,
    providers,
    orders,
    settings,
    loading,
    coldStarting,
    error,
    bootstrap,
    refreshOrders,
    saveSettings,
    resetSettings,
    resetDemoOrders,
  }
}
