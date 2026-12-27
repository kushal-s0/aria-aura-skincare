import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function formatINR(value: number): string {
  return `₹${value.toLocaleString('en-IN')}`
}

export function formatDuration(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds))
  const mins = Math.floor(s / 60)
  const rem = s % 60
  return `${String(mins).padStart(2, '0')}:${String(rem).padStart(2, '0')}`
}

export function formatLatency(ms: number | null | undefined): string {
  if (ms == null || Number.isNaN(ms)) return '—'
  if (ms < 1000) return `${Math.round(ms)} ms`
  return `${(ms / 1000).toFixed(2)} s`
}

export function formatTime(iso: string): string {
  try {
    return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
  } catch {
    return ''
  }
}

export function formatDateTime(iso: string): string {
  try {
    return new Date(iso).toLocaleString([], {
      day: '2-digit',
      month: 'short',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return iso
  }
}

export function humanizeLabel(value: string): string {
  return value
    .replace(/_/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (c) => c.toUpperCase())
}

export function statusBadgeClass(status: string): string {
  switch (status) {
    case 'Processing':
      return 'bg-amber-50 text-amber-800 border-amber-200'
    case 'Shipped':
      return 'bg-sky-50 text-sky-800 border-sky-200'
    case 'Out for Delivery':
      return 'bg-indigo-50 text-indigo-800 border-indigo-200'
    case 'Delivered':
    case 'RESOLVED':
      return 'bg-emerald-50 text-emerald-800 border-emerald-200'
    case 'Cancelled':
    case 'ESCALATED':
      return 'bg-rose-50 text-rose-800 border-rose-200'
    case 'NEEDS_FOLLOW_UP':
      return 'bg-amber-50 text-amber-800 border-amber-200'
    case 'ABANDONED':
      return 'bg-slate-100 text-slate-600 border-slate-200'
    default:
      return 'bg-sage-50 text-sage-800 border-sage-200'
  }
}
