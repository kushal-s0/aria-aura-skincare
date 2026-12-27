import { useCallback, useEffect, useState } from 'react'
import {
  PhoneCall,
  CheckCircle2,
  Headphones,
  AlertCircle,
  Clock,
  Gauge,
  RefreshCw,
  BarChart3,
} from 'lucide-react'
import {
  ResponsiveContainer,
  LineChart,
  Line,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { api } from '@/lib/api'
import { formatDateTime, formatDuration, formatLatency, humanizeLabel, statusBadgeClass } from '@/lib/utils'
import type { DashboardMetrics, NavPage } from '@/types'

const PIE_COLORS = ['#466859', '#D97706', '#DC2626', '#64748B', '#0284C7']

interface DashboardPageProps {
  onNavigate: (page: NavPage) => void
  onOpenCall?: (callId: string) => void
}

export function DashboardPage({ onNavigate, onOpenCall }: DashboardPageProps) {
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await api.getDashboardMetrics()
      setMetrics(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard metrics.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  if (loading) {
    return <div className="py-20 text-center text-sm text-muted-foreground">Loading live analytics from database...</div>
  }

  if (error) {
    return (
      <Card className="p-6 text-center space-y-3">
        <p className="text-sm text-rose-700">{error}</p>
        <Button variant="outline" size="sm" onClick={() => void load()}>Retry</Button>
      </Card>
    )
  }

  if (!metrics || metrics.total_calls === 0) {
    return (
      <Card className="p-12 text-center space-y-3">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-sage-50 text-sage-600">
          <BarChart3 className="h-6 w-6" />
        </div>
        <h2 className="text-lg font-semibold text-foreground">No Call Data Yet</h2>
        <p className="mx-auto max-w-md text-sm text-muted-foreground">
          This manager dashboard uses 100% real database-backed call records with zero fabricated metrics. Complete a call with Aria to populate KPIs, charts, and follow-up tracking.
        </p>
        <div className="pt-2">
          <Button onClick={() => onNavigate('live')}>Go to Live Agent</Button>
        </div>
      </Card>
    )
  }

  const intentData = metrics.top_intents.map((i) => ({ ...i, label: humanizeLabel(i.intent) }))
  const resolutionData = metrics.resolution_breakdown.map((r) => ({ ...r, label: humanizeLabel(r.status) }))

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-sm text-muted-foreground">
            Real-time operational metrics computed from persisted calls in your workspace.
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={() => void load()}>
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </Button>
      </div>

      {/* KPI Row */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardContent className="p-5 flex items-start justify-between">
            <div>
              <p className="text-xs font-medium text-muted-foreground">Total Calls Handled</p>
              <p className="mt-1 text-2xl font-bold text-foreground">{metrics.total_calls}</p>
              <p className="mt-1 text-[11px] text-muted-foreground">
                {metrics.resolved_calls} resolved ({metrics.resolution_rate}%)
              </p>
            </div>
            <div className="rounded-lg bg-sage-50 p-2 text-sage-600">
              <PhoneCall className="h-5 w-5" />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-5 flex items-start justify-between">
            <div>
              <p className="text-xs font-medium text-muted-foreground">Resolution Rate</p>
              <p className="mt-1 text-2xl font-bold text-emerald-700">{metrics.resolution_rate}%</p>
              <p className="mt-1 text-[11px] text-muted-foreground">
                {metrics.needs_follow_up} need follow-up
              </p>
            </div>
            <div className="rounded-lg bg-emerald-50 p-2 text-emerald-600">
              <CheckCircle2 className="h-5 w-5" />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-5 flex items-start justify-between">
            <div>
              <p className="text-xs font-medium text-muted-foreground">Human Handoffs</p>
              <p className="mt-1 text-2xl font-bold text-amber-700">{metrics.human_handoffs}</p>
              <p className="mt-1 text-[11px] text-muted-foreground">Damaged / escalated / requested</p>
            </div>
            <div className="rounded-lg bg-amber-50 p-2 text-amber-600">
              <Headphones className="h-5 w-5" />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-5 flex items-start justify-between">
            <div>
              <p className="text-xs font-medium text-muted-foreground">Response Latency (Avg / Med)</p>
              <p className="mt-1 text-2xl font-bold text-foreground font-mono">
                {formatLatency(metrics.avg_response_latency_ms)}
              </p>
              <p className="mt-1 text-[11px] text-muted-foreground inline-flex items-center gap-1">
                <Clock className="h-3 w-3" /> Median {formatLatency(metrics.median_response_latency_ms)} · Avg call {formatDuration(metrics.avg_call_duration_seconds)}
              </p>
            </div>
            <div className="rounded-lg bg-sky-50 p-2 text-sky-600">
              <Gauge className="h-5 w-5" />
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Charts Row */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Call Volume Over Time</CardTitle>
            <CardDescription>Daily handled calls (UTC)</CardDescription>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={metrics.call_volume_over_time}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E8E3DA" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line type="monotone" dataKey="calls" stroke="#466859" strokeWidth={2.5} dot={{ r: 4, fill: '#466859' }} />
              </LineChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Top Customer Intents</CardTitle>
            <CardDescription>Derived from actual transcripts and executed tools</CardDescription>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={intentData} layout="vertical" margin={{ left: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E8E3DA" />
                <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="label" width={115} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#5A806E" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>

      {/* Breakdown & Language */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Resolution Breakdown</CardTitle>
            <CardDescription>Outcome distribution across completed calls</CardDescription>
          </CardHeader>
          <CardContent className="h-64 flex items-center justify-center">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={resolutionData} dataKey="count" nameKey="label" cx="50%" cy="50%" innerRadius={50} outerRadius={85} paddingAngle={3}>
                  {resolutionData.map((_, i) => (
                    <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
            <div className="space-y-1.5 text-xs pr-4 min-w-[140px]">
              {resolutionData.map((entry, i) => (
                <div key={entry.status} className="flex items-center justify-between gap-2">
                  <span className="flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: PIE_COLORS[i % PIE_COLORS.length] }} />
                    {entry.label}
                  </span>
                  <span className="font-mono font-semibold">{entry.count}</span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Language Distribution</CardTitle>
            <CardDescription>Auto-detected and manager-configured call languages</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 pt-4">
            {metrics.language_distribution.map((row) => {
              const pct = Math.round((row.count / metrics.total_calls) * 100)
              return (
                <div key={row.language} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium text-foreground">{row.language}</span>
                    <span className="font-mono text-muted-foreground">
                      {row.count} ({pct}%)
                    </span>
                  </div>
                  <div className="h-2 w-full rounded-full bg-sage-100 overflow-hidden">
                    <div className="h-full rounded-full bg-sage-600" style={{ width: `${pct}%` }} />
                  </div>
                </div>
              )
            })}
          </CardContent>
        </Card>
      </div>

      {/* Follow-up Table */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 text-amber-600" />
            Calls Needing Follow-Up / Escalated
          </CardTitle>
          <CardDescription>Human handoffs, incomplete calls, and unresolved issues</CardDescription>
        </CardHeader>
        <CardContent>
          {metrics.follow_up_calls.length === 0 ? (
            <p className="py-6 text-center text-xs text-muted-foreground">All calls are cleanly resolved right now.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-border text-[11px] uppercase text-muted-foreground">
                  <tr>
                    <th className="py-2 pr-4">Call ID</th>
                    <th className="py-2 pr-4">Intent</th>
                    <th className="py-2 pr-4">Order</th>
                    <th className="py-2 pr-4">Status</th>
                    <th className="py-2 pr-4">Time</th>
                    <th className="py-2">Summary</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/70">
                  {metrics.follow_up_calls.map((c) => (
                    <tr key={c.call_id} className="hover:bg-sage-50/50">
                      <td className="py-2.5 pr-4">
                        <button
                          type="button"
                          onClick={() => onOpenCall?.(c.call_id)}
                          className="font-mono font-semibold text-sage-700 hover:underline"
                        >
                          {c.call_id}
                        </button>
                      </td>
                      <td className="py-2.5 pr-4">{humanizeLabel(c.customer_intent)}</td>
                      <td className="py-2.5 pr-4 font-mono">{c.order_id || '—'}</td>
                      <td className="py-2.5 pr-4">
                        <Badge className={statusBadgeClass(c.resolution_status)}>{humanizeLabel(c.resolution_status)}</Badge>
                      </td>
                      <td className="py-2.5 pr-4 whitespace-nowrap text-muted-foreground">{formatDateTime(c.started_at)}</td>
                      <td className="py-2.5 max-w-xs truncate text-muted-foreground">{c.call_summary}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
