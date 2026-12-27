import { useCallback, useEffect, useState } from 'react'
import { Download, Search, RefreshCw, History, CheckCircle2, XCircle } from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { HandoffCard } from '@/components/HandoffCard'
import { api } from '@/lib/api'
import { formatDateTime, formatDuration, formatLatency, formatTime, humanizeLabel, statusBadgeClass } from '@/lib/utils'
import type { CallRecord } from '@/types'

interface CallHistoryPageProps {
  initialCallId?: string | null
  onClearInitialCall?: () => void
}

const INTENTS = [
  'ALL',
  'ORDER_STATUS',
  'CANCEL_ORDER',
  'RETURN_REFUND',
  'DAMAGED_ITEM',
  'MEDICAL_ADVICE',
  'HUMAN_HANDOFF',
  'SHIPPING_POLICY',
  'COD_POLICY',
  'GENERAL_INQUIRY',
]

const RESOLUTIONS = ['ALL', 'RESOLVED', 'ESCALATED', 'NEEDS_FOLLOW_UP', 'ABANDONED']

export function CallHistoryPage({ initialCallId, onClearInitialCall }: CallHistoryPageProps) {
  const [calls, setCalls] = useState<CallRecord[]>([])
  const [selected, setSelected] = useState<CallRecord | null>(null)
  const [search, setSearch] = useState('')
  const [intent, setIntent] = useState('ALL')
  const [resolution, setResolution] = useState('ALL')
  const [dateFrom, setDateFrom] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await api.getCalls({
        search: search || undefined,
        intent,
        resolution,
        date_from: dateFrom || undefined,
      })
      setCalls(res.calls)
      if (initialCallId) {
        const hit = res.calls.find((c) => c.call_id === initialCallId)
        if (hit) setSelected(hit)
        onClearInitialCall?.()
      } else if (selected) {
        const refreshed = res.calls.find((c) => c.call_id === selected.call_id)
        if (refreshed) setSelected(refreshed)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load call history.')
    } finally {
      setLoading(false)
    }
  }, [dateFrom, initialCallId, intent, onClearInitialCall, resolution, search])

  useEffect(() => {
    const t = window.setTimeout(() => void load(), 150)
    return () => window.clearTimeout(t)
  }, [load])

  const handleExport = async (callId: string) => {
    try {
      await api.downloadCallJson(callId)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Export failed.')
    }
  }

  return (
    <div className="space-y-5">
      {/* Filters */}
      <Card>
        <CardContent className="p-4">
          <div className="grid gap-3 md:grid-cols-5">
            <div className="relative md:col-span-2">
              <Search className="h-4 w-4 text-muted-foreground absolute left-3 top-3" />
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search Call ID, Order ID, or summary..."
                className="pl-9"
              />
            </div>
            <select
              value={intent}
              onChange={(e) => setIntent(e.target.value)}
              className="h-10 rounded-lg border border-input bg-white px-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              aria-label="Filter by intent"
            >
              {INTENTS.map((item) => (
                <option key={item} value={item}>
                  {item === 'ALL' ? 'All Intents' : humanizeLabel(item)}
                </option>
              ))}
            </select>
            <select
              value={resolution}
              onChange={(e) => setResolution(e.target.value)}
              className="h-10 rounded-lg border border-input bg-white px-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              aria-label="Filter by resolution"
            >
              {RESOLUTIONS.map((item) => (
                <option key={item} value={item}>
                  {item === 'ALL' ? 'All Resolutions' : humanizeLabel(item)}
                </option>
              ))}
            </select>
            <div className="flex gap-2">
              <Input
                type="date"
                value={dateFrom}
                onChange={(e) => setDateFrom(e.target.value)}
                aria-label="Filter from date"
              />
              <Button variant="outline" size="icon" onClick={() => void load()} aria-label="Refresh call history">
                <RefreshCw className="h-4 w-4" />
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2 text-xs text-rose-800">{error}</div>
      )}

      <div className="grid gap-5 lg:grid-cols-12">
        {/* Call List */}
        <Card className="lg:col-span-5">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">Recorded Calls ({calls.length})</CardTitle>
            <CardDescription>Persisted in database across refreshes and restarts.</CardDescription>
          </CardHeader>
          <CardContent className="p-0">
            {loading ? (
              <div className="p-8 text-center text-xs text-muted-foreground">Loading calls...</div>
            ) : calls.length === 0 ? (
              <div className="p-10 text-center space-y-2">
                <History className="mx-auto h-8 w-8 text-sage-300" />
                <p className="text-xs font-medium text-foreground">No matching calls found</p>
                <p className="text-[11px] text-muted-foreground">Complete a call with Aria to inspect transcripts and JSON exports.</p>
              </div>
            ) : (
              <div className="divide-y divide-border max-h-[620px] overflow-y-auto">
                {calls.map((c) => {
                  const active = selected?.call_id === c.call_id
                  return (
                    <button
                      key={c.call_id}
                      type="button"
                      onClick={() => setSelected(c)}
                      className={`w-full text-left p-4 transition-colors hover:bg-sage-50/70 ${
                        active ? 'bg-sage-50 border-l-4 border-l-sage-600' : ''
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-xs font-bold text-sage-800">{c.call_id}</span>
                        <Badge className={statusBadgeClass(c.resolution_status)}>{humanizeLabel(c.resolution_status)}</Badge>
                      </div>
                      <div className="mt-1 flex items-center justify-between text-xs text-foreground">
                        <span className="font-medium">{humanizeLabel(c.customer_intent)}</span>
                        <span className="font-mono text-[11px] text-muted-foreground">{c.order_id || 'No order'}</span>
                      </div>
                      <p className="mt-1 text-[11px] text-muted-foreground line-clamp-2">{c.call_summary}</p>
                      <div className="mt-2 flex items-center justify-between text-[10px] text-muted-foreground">
                        <span>{formatDateTime(c.started_at)}</span>
                        <span>{c.language} · {formatDuration(c.duration_seconds)} · {formatLatency(c.avg_latency_ms)}</span>
                      </div>
                    </button>
                  )
                })}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Call Detail View */}
        <div className="lg:col-span-7 space-y-4">
          {!selected ? (
            <Card className="p-12 text-center text-xs text-muted-foreground">
              Select a call record on the left to view its redacted transcript, latency breakdown, tool logs, and JSON export.
            </Card>
          ) : (
            <>
              <Card>
                <CardHeader className="flex flex-row items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <CardTitle className="font-mono text-lg">{selected.call_id}</CardTitle>
                      <Badge className={statusBadgeClass(selected.resolution_status)}>{humanizeLabel(selected.resolution_status)}</Badge>
                      <Badge variant="outline">{selected.language}</Badge>
                      <Badge variant="muted">{selected.customer_sentiment}</Badge>
                    </div>
                    <CardDescription className="mt-1">{selected.call_summary}</CardDescription>
                  </div>
                  <Button variant="outline" size="sm" onClick={() => void handleExport(selected.call_id)}>
                    <Download className="h-3.5 w-3.5" />
                    Export JSON
                  </Button>
                </CardHeader>
                <CardContent className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                  <div className="rounded-lg bg-cream-50 p-2.5 border border-border">
                    <div className="text-[10px] text-muted-foreground">Order ID</div>
                    <div className="font-mono font-semibold">{selected.order_id || '—'}</div>
                  </div>
                  <div className="rounded-lg bg-cream-50 p-2.5 border border-border">
                    <div className="text-[10px] text-muted-foreground">Verified</div>
                    <div className="font-semibold">{selected.customer_verified ? 'Yes' : 'No'}</div>
                  </div>
                  <div className="rounded-lg bg-cream-50 p-2.5 border border-border">
                    <div className="text-[10px] text-muted-foreground">Duration</div>
                    <div className="font-mono font-semibold">{formatDuration(selected.duration_seconds)}</div>
                  </div>
                  <div className="rounded-lg bg-cream-50 p-2.5 border border-border">
                    <div className="text-[10px] text-muted-foreground">Avg / Med Latency</div>
                    <div className="font-mono font-semibold">
                      {formatLatency(selected.avg_latency_ms)} / {formatLatency(selected.median_latency_ms)}
                    </div>
                  </div>
                </CardContent>
              </Card>

              {selected.handoff_details && <HandoffCard handoff={selected.handoff_details} />}

              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm">Transcript (Phone Digits Redacted)</CardTitle>
                </CardHeader>
                <CardContent className="space-y-2 max-h-72 overflow-y-auto">
                  {selected.transcript.map((t, i) => (
                    <div key={i} className="rounded-lg border border-border bg-cream-50/50 px-3 py-2 text-xs">
                      <div className="flex items-center justify-between text-[10px] text-muted-foreground mb-1">
                        <span className="font-semibold uppercase text-foreground">{t.speaker}</span>
                        <span className="flex items-center gap-2">
                          {t.latency_ms != null && <span className="font-mono text-sage-700">{formatLatency(t.latency_ms)}</span>}
                          <span>{formatTime(t.timestamp)}</span>
                        </span>
                      </div>
                      <p className="text-foreground">{t.text}</p>
                    </div>
                  ))}
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm">Tool Activity ({selected.tool_logs.length})</CardTitle>
                </CardHeader>
                <CardContent className="space-y-2">
                  {selected.tool_logs.length === 0 ? (
                    <p className="text-xs text-muted-foreground">No tools were invoked during this call.</p>
                  ) : (
                    selected.tool_logs.map((log, i) => (
                      <div key={i} className="rounded-lg border border-border p-2.5 text-[11px] space-y-1.5 bg-white">
                        <div className="flex items-center justify-between">
                          <span className="font-mono font-semibold text-sage-800">{log.tool_name}</span>
                          <span className="inline-flex items-center gap-1">
                            {log.success ? <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" /> : <XCircle className="h-3.5 w-3.5 text-rose-500" />}
                            <span className="font-mono text-[10px] text-muted-foreground">{Math.round(log.duration_ms)}ms</span>
                          </span>
                        </div>
                        <pre className="overflow-x-auto rounded bg-cream-50 p-2 font-mono text-[10px]">
                          {JSON.stringify({ args: log.arguments, result: log.result }, null, 2)}
                        </pre>
                      </div>
                    ))
                  )}
                </CardContent>
              </Card>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
