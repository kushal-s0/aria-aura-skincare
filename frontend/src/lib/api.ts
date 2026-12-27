import type {
  CallRecord,
  DashboardMetrics,
  OrderRecord,
  VoiceSettings,
  WorkspaceBootstrap,
} from '@/types'

const STORAGE_ID_KEY = 'aria_workspace_id'
const STORAGE_TOKEN_KEY = 'aria_workspace_token'

export function getApiBaseUrl(): string {
  const envUrl = import.meta.env.VITE_API_BASE_URL as string | undefined
  if (envUrl && envUrl.trim()) return envUrl.trim().replace(/\/$/, '')
  return ''
}

export function getWsBaseUrl(): string {
  const envWs = import.meta.env.VITE_WS_BASE_URL as string | undefined
  if (envWs && envWs.trim()) return envWs.trim().replace(/\/$/, '')
  const api = getApiBaseUrl()
  if (api) return api.replace(/^http/, 'ws')
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${protocol}//${window.location.host}`
}

export function getStoredWorkspace(): { id: string; token: string } | null {
  try {
    const id = localStorage.getItem(STORAGE_ID_KEY)
    const token = localStorage.getItem(STORAGE_TOKEN_KEY)
    if (id && token) return { id, token }
  } catch {
    // ignore storage errors
  }
  return null
}

export function storeWorkspace(id: string, token: string): void {
  try {
    localStorage.setItem(STORAGE_ID_KEY, id)
    localStorage.setItem(STORAGE_TOKEN_KEY, token)
  } catch {
    // ignore storage errors
  }
}

async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  timeoutMs = 25000,
): Promise<T> {
  const ws = getStoredWorkspace()
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string> | undefined),
  }
  if (options.body && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json'
  }
  if (ws) {
    headers['X-Workspace-Id'] = ws.id
    headers['X-Workspace-Token'] = ws.token
  }

  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), timeoutMs)

  try {
    const res = await fetch(`${getApiBaseUrl()}${path}`, {
      ...options,
      headers,
      signal: controller.signal,
    })
    if (!res.ok) {
      let detail = `Request failed (${res.status})`
      try {
        const body = await res.json()
        detail = body.detail || body.message || detail
      } catch {
        // ignore parse failure
      }
      throw new Error(detail)
    }
    return (await res.json()) as T
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new Error('The server is waking up or took too long to respond. Please try again in a moment.')
    }
    throw err
  } finally {
    window.clearTimeout(timer)
  }
}

export const api = {
  async bootstrapWorkspace(): Promise<WorkspaceBootstrap> {
    const data = await apiRequest<WorkspaceBootstrap>('/api/workspace/bootstrap', { method: 'POST' }, 65000)
    storeWorkspace(data.workspace_id, data.workspace_token)
    return data
  },

  getOrders(): Promise<OrderRecord[]> {
    return apiRequest<OrderRecord[]>('/api/orders')
  },

  resetDemoOrders(): Promise<{ message: string; orders_restored: number; orders: OrderRecord[] }> {
    return apiRequest('/api/workspace/reset-demo', { method: 'POST' })
  },

  getSettings(): Promise<VoiceSettings> {
    return apiRequest<VoiceSettings>('/api/settings')
  },

  updateSettings(payload: Omit<VoiceSettings, 'updated_at' | 'policy_warnings'>): Promise<VoiceSettings> {
    return apiRequest<VoiceSettings>('/api/settings', {
      method: 'PUT',
      body: JSON.stringify(payload),
    })
  },

  resetSettings(): Promise<VoiceSettings> {
    return apiRequest<VoiceSettings>('/api/settings/reset', { method: 'POST' })
  },

  getCalls(params?: {
    search?: string
    intent?: string
    resolution?: string
    date_from?: string
    date_to?: string
  }): Promise<{ total: number; calls: CallRecord[] }> {
    const qs = new URLSearchParams()
    if (params?.search) qs.set('search', params.search)
    if (params?.intent && params.intent !== 'ALL') qs.set('intent', params.intent)
    if (params?.resolution && params.resolution !== 'ALL') qs.set('resolution', params.resolution)
    if (params?.date_from) qs.set('date_from', params.date_from)
    if (params?.date_to) qs.set('date_to', params.date_to)
    const suffix = qs.toString() ? `?${qs.toString()}` : ''
    return apiRequest<{ total: number; calls: CallRecord[] }>(`/api/calls${suffix}`)
  },

  getCallDetail(callId: string): Promise<CallRecord> {
    return apiRequest<CallRecord>(`/api/calls/${encodeURIComponent(callId)}`)
  },

  async downloadCallJson(callId: string): Promise<void> {
    const ws = getStoredWorkspace()
    const headers: Record<string, string> = {}
    if (ws) {
      headers['X-Workspace-Id'] = ws.id
      headers['X-Workspace-Token'] = ws.token
    }
    const res = await fetch(`${getApiBaseUrl()}/api/calls/${encodeURIComponent(callId)}/export`, { headers })
    if (!res.ok) throw new Error('Failed to export call record JSON.')
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${callId}.json`
    a.click()
    URL.revokeObjectURL(url)
  },

  getDashboardMetrics(): Promise<DashboardMetrics> {
    return apiRequest<DashboardMetrics>('/api/dashboard/metrics')
  },

  getBackendVoices(): Promise<{
    default_provider: string
    sarvam_available: boolean
    sarvam_voices: Array<{ id: string; speaker: string; label: string; lang: string }>
  }> {
    return apiRequest('/api/tts/voices')
  },

  synthesizeBackendTTS(payload: {
    text: string
    language: string
    voice_id: string
    speed: number
  }): Promise<{ provider: string; audio_base64: string | null; mime_type: string | null; fallback_reason: string | null }> {
    return apiRequest('/api/tts/synthesize', { method: 'POST', body: JSON.stringify(payload) })
  },
}
