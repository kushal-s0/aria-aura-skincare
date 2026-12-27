import { useState } from 'react'
import { ChevronDown, ChevronUp, FlaskConical } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { formatINR, statusBadgeClass } from '@/lib/utils'
import type { OrderRecord } from '@/types'

interface DemoOrdersHelperProps {
  orders: OrderRecord[]
  defaultOpen?: boolean
}

export function DemoOrdersHelper({ orders, defaultOpen = false }: DemoOrdersHelperProps) {
  const [open, setOpen] = useState(defaultOpen)

  return (
    <Card className="border-dashed border-sage-300 bg-cream-50">
      <CardHeader className="py-3">
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          className="flex w-full items-center justify-between text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded-md"
        >
          <CardTitle className="flex items-center gap-2 text-xs font-semibold text-sage-800">
            <FlaskConical className="h-4 w-4 text-sage-600" />
            Evaluator Test Helper — Fictional Sample Orders &amp; Phone Digits
          </CardTitle>
          {open ? <ChevronUp className="h-4 w-4 text-sage-600" /> : <ChevronDown className="h-4 w-4 text-sage-600" />}
        </button>
      </CardHeader>
      {open && (
        <CardContent className="pt-0 pb-4">
          <p className="mb-2.5 text-[11px] text-muted-foreground">
            Fictional test data only. A production deployment would use OTP/auth verification instead of last 4 phone digits.
          </p>
          <div className="grid gap-2 sm:grid-cols-2">
            {orders.map((o) => (
              <div
                key={o.order_id}
                className="flex flex-col gap-1 rounded-lg border border-border bg-white px-3 py-2 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-semibold text-sage-800">{o.order_id}</span>
                  <Badge className={statusBadgeClass(o.status)}>{o.status}</Badge>
                </div>
                <div className="flex items-center justify-between text-[11px] text-foreground">
                  <span className="font-medium truncate">{o.customer_name}</span>
                  <span className="font-mono text-sage-700 font-semibold">Digits: {o.phone_last_four}</span>
                </div>
                <div className="flex items-center justify-between text-[11px] text-muted-foreground">
                  <span className="truncate pr-2">{o.item_name}</span>
                  <span className="shrink-0">{formatINR(o.value_inr)} · {o.payment_method}</span>
                </div>
                {o.delivery_notes && (
                  <span className="text-[10px] text-muted-foreground italic">{o.delivery_notes}</span>
                )}
              </div>
            ))}
          </div>
        </CardContent>
      )}
    </Card>
  )
}
