import { useState } from 'react'
import { RotateCcw, Package, ShieldAlert, CheckCircle2 } from 'lucide-react'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog'
import { formatINR, statusBadgeClass } from '@/lib/utils'
import type { OrderRecord } from '@/types'

interface DemoOrdersPageProps {
  orders: OrderRecord[]
  isCallActive: boolean
  onResetDemoOrders: () => Promise<{ message: string }>
}

export function DemoOrdersPage({ orders, isCallActive, onResetDemoOrders }: DemoOrdersPageProps) {
  const [open, setOpen] = useState(false)
  const [resetting, setResetting] = useState(false)
  const [message, setMessage] = useState<string | null>(null)

  const handleConfirmReset = async () => {
    setResetting(true)
    setMessage(null)
    try {
      const res = await onResetDemoOrders()
      setMessage(res.message)
      setOpen(false)
    } catch (err) {
      setMessage(err instanceof Error ? err.message : 'Failed to reset demo orders.')
    } finally {
      setResetting(false)
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-sm text-muted-foreground">
            Live database orders scoped to your isolated demo workspace. Cancelled orders update immediately after confirmation.
          </p>
        </div>

        <Dialog open={open} onOpenChange={setOpen}>
          <DialogTrigger asChild>
            <Button variant="outline" size="sm" disabled={isCallActive}>
              <RotateCcw className="h-3.5 w-3.5" />
              Reset Demo Data
            </Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Reset Aura Skincare Demo Orders?</DialogTitle>
              <DialogDescription>
                This will restore all six fictional orders (ORD-101 through ORD-106) back to their original seed status in your workspace. Call history is preserved.
              </DialogDescription>
            </DialogHeader>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
              <Button onClick={() => void handleConfirmReset()} disabled={resetting}>
                {resetting ? 'Restoring...' : 'Confirm Reset'}
              </Button>
            </div>
          </DialogContent>
        </Dialog>
      </div>

      {isCallActive && (
        <div className="flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
          <ShieldAlert className="h-4 w-4 shrink-0" />
          Reset Demo Data is disabled while a live call is active to keep session state consistent.
        </div>
      )}

      {message && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-900">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          {message}
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Package className="h-4 w-4 text-sage-600" />
            Sample Order Database (6 Records)
          </CardTitle>
          <CardDescription>
            Fictional test data only. Production systems would use stronger OTP/authenticated verification.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border text-[11px] uppercase text-muted-foreground">
                <tr>
                  <th className="py-2.5 pr-4">Order ID</th>
                  <th className="py-2.5 pr-4">Customer</th>
                  <th className="py-2.5 pr-4">Last 4 Digits</th>
                  <th className="py-2.5 pr-4">Item</th>
                  <th className="py-2.5 pr-4">Value</th>
                  <th className="py-2.5 pr-4">Payment</th>
                  <th className="py-2.5 pr-4">Status</th>
                  <th className="py-2.5 pr-4">Courier / Tracking</th>
                  <th className="py-2.5">Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/70">
                {orders.map((o) => (
                  <tr key={o.order_id} className="hover:bg-sage-50/40">
                    <td className="py-3 pr-4 font-mono font-bold text-sage-800">{o.order_id}</td>
                    <td className="py-3 pr-4 font-medium">{o.customer_name}</td>
                    <td className="py-3 pr-4 font-mono text-sage-700 font-semibold">{o.phone_last_four}</td>
                    <td className="py-3 pr-4">{o.item_name}</td>
                    <td className="py-3 pr-4 font-mono">{formatINR(o.value_inr)}</td>
                    <td className="py-3 pr-4">{o.payment_method}</td>
                    <td className="py-3 pr-4">
                      <Badge className={statusBadgeClass(o.status)}>{o.status}</Badge>
                    </td>
                    <td className="py-3 pr-4 font-mono text-[11px] text-muted-foreground">
                      {o.courier ? `${o.courier} (${o.tracking_number})` : '—'}
                    </td>
                    <td className="py-3 text-muted-foreground">{o.delivery_notes || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
