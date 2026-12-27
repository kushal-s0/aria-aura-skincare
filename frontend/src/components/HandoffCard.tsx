import { Headphones, ShieldCheck, ShieldAlert, Clock } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { formatDateTime } from '@/lib/utils'
import type { HandoffDetails } from '@/types'

interface HandoffCardProps {
  handoff: HandoffDetails
}

export function HandoffCard({ handoff }: HandoffCardProps) {
  const isVerified = handoff.verification_status.toLowerCase().startsWith('verified')

  return (
    <Card className="border-amber-300 bg-amber-50/60">
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between gap-2">
          <CardTitle className="flex items-center gap-2 text-sm text-amber-950">
            <Headphones className="h-4 w-4 text-amber-700" />
            Human Support Handoff Card
          </CardTitle>
          <Badge className="border-amber-300 bg-amber-100 text-amber-900">Simulated</Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-2.5 text-xs text-amber-950">
        <div className="grid grid-cols-2 gap-2">
          <div>
            <span className="block text-[10px] uppercase tracking-wider text-amber-800/80">Customer</span>
            <span className="font-medium">{handoff.customer_name || 'Not verified / not disclosed'}</span>
          </div>
          <div>
            <span className="block text-[10px] uppercase tracking-wider text-amber-800/80">Order ID</span>
            <span className="font-mono font-medium">{handoff.order_id || '—'}</span>
          </div>
          <div>
            <span className="block text-[10px] uppercase tracking-wider text-amber-800/80">Verification</span>
            <span className="inline-flex items-center gap-1 font-medium">
              {isVerified ? (
                <ShieldCheck className="h-3.5 w-3.5 text-emerald-700" />
              ) : (
                <ShieldAlert className="h-3.5 w-3.5 text-amber-700" />
              )}
              {handoff.verification_status}
            </span>
          </div>
          <div>
            <span className="block text-[10px] uppercase tracking-wider text-amber-800/80">Timestamp</span>
            <span className="inline-flex items-center gap-1 font-medium">
              <Clock className="h-3 w-3" />
              {formatDateTime(handoff.timestamp)}
            </span>
          </div>
        </div>
        <div>
          <span className="block text-[10px] uppercase tracking-wider text-amber-800/80">Reason</span>
          <p className="font-medium">{handoff.reason}</p>
        </div>
        <div>
          <span className="block text-[10px] uppercase tracking-wider text-amber-800/80">Summary</span>
          <p className="text-amber-900/90">{handoff.summary}</p>
        </div>
        <p className="rounded-md border border-amber-200 bg-white/80 px-2.5 py-1.5 text-[11px] text-amber-900">
          {handoff.notice}
        </p>
      </CardContent>
    </Card>
  )
}
