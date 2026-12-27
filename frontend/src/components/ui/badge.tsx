import * as React from 'react'
import { cn } from '@/lib/utils'

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: 'default' | 'outline' | 'muted'
}

export function Badge({ className, variant = 'default', ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition-colors',
        variant === 'default' && 'border-sage-200 bg-sage-50 text-sage-800',
        variant === 'outline' && 'border-border bg-white text-foreground',
        variant === 'muted' && 'border-transparent bg-muted text-muted-foreground',
        className,
      )}
      {...props}
    />
  )
}
