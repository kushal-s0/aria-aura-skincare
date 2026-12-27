import { useState } from 'react'
import {
  PhoneCall,
  LayoutDashboard,
  History,
  Package,
  Sliders,
  Sparkles,
  Menu,
  X,
  Leaf,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { Badge } from '@/components/ui/badge'
import type { NavPage, ProviderStatus } from '@/types'

interface LayoutProps {
  activePage: NavPage
  onNavigate: (page: NavPage) => void
  providers: ProviderStatus | null
  coldStarting: boolean
  isCallActive: boolean
  children: React.ReactNode
}

const NAV_ITEMS: Array<{ id: NavPage; label: string; icon: typeof PhoneCall }> = [
  { id: 'live', label: 'Live Agent', icon: PhoneCall },
  { id: 'dashboard', label: 'Manager Dashboard', icon: LayoutDashboard },
  { id: 'history', label: 'Call History', icon: History },
  { id: 'orders', label: 'Demo Orders', icon: Package },
  { id: 'settings', label: 'Voice Settings', icon: Sliders },
]

export function Layout({
  activePage,
  onNavigate,
  providers,
  coldStarting,
  isCallActive,
  children,
}: LayoutProps) {
  const [mobileOpen, setMobileOpen] = useState(false)

  const handleNav = (id: NavPage) => {
    onNavigate(id)
    setMobileOpen(false)
  }

  return (
    <div className="flex min-h-screen bg-background">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:sticky lg:top-0 lg:h-screen lg:w-64 lg:shrink-0 lg:flex-col lg:border-r lg:border-border lg:bg-white">
        <div className="flex h-16 items-center gap-2.5 border-b border-border px-5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-sage-600 text-white shadow-sm">
            <Leaf className="h-5 w-5" />
          </div>
          <div className="leading-tight">
            <div className="text-sm font-bold tracking-tight text-foreground">Aura Skincare</div>
            <div className="text-[11px] text-muted-foreground">Aria Voice Support</div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3" aria-label="Main navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon
            const active = activePage === item.id
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handleNav(item.id)}
                className={cn(
                  'flex w-full items-center justify-between rounded-lg px-3 py-2.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                  active
                    ? 'bg-sage-600 text-white shadow-sm'
                    : 'text-foreground/80 hover:bg-sage-50 hover:text-foreground',
                )}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4" />
                  {item.label}
                </span>
                {item.id === 'live' && isCallActive && (
                  <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" aria-label="Call active" />
                )}
              </button>
            )
          })}
        </nav>

        <div className="border-t border-border p-4 space-y-2.5 text-[11px]">
          <div className="flex items-center gap-1.5 font-semibold text-sage-800">
            <Sparkles className="h-3.5 w-3.5" />
            Stack Status (₹0 Mode)
          </div>
          <div className="space-y-1 text-muted-foreground">
            <div className="flex items-center justify-between">
              <span>STT / LLM</span>
              <Badge className={!providers?.llm_configured ? 'bg-amber-50 text-amber-800 border-amber-200' : 'bg-emerald-50 text-emerald-800 border-emerald-200'}>
                {providers?.llm_configured ? 'Groq Ready' : 'Key Needed'}
              </Badge>
            </div>
            <div className="flex items-center justify-between">
              <span>TTS Output</span>
              <span className="font-medium text-foreground">
                {providers?.sarvam_available ? 'Browser + Sarvam' : 'Browser TTS'}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span>Database</span>
              <span className="font-medium uppercase text-foreground">
                {providers?.database_dialect || 'SQLite'}
              </span>
            </div>
          </div>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="fixed inset-0 bg-slate-900/40" onClick={() => setMobileOpen(false)} />
          <div className="fixed left-0 top-0 bottom-0 flex w-64 flex-col bg-white shadow-xl">
            <div className="flex h-16 items-center justify-between border-b border-border px-4">
              <div className="flex items-center gap-2">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-sage-600 text-white">
                  <Leaf className="h-4 w-4" />
                </div>
                <span className="text-sm font-bold">Aura Skincare</span>
              </div>
              <button
                type="button"
                aria-label="Close menu"
                onClick={() => setMobileOpen(false)}
                className="rounded-md p-1.5 hover:bg-sage-50"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <nav className="flex-1 space-y-1 p-3">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon
                const active = activePage === item.id
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => handleNav(item.id)}
                    className={cn(
                      'flex w-full items-center gap-2.5 rounded-lg px-3 py-2.5 text-sm font-medium',
                      active ? 'bg-sage-600 text-white' : 'text-foreground/80 hover:bg-sage-50',
                    )}
                  >
                    <Icon className="h-4 w-4" />
                    {item.label}
                  </button>
                )
              })}
            </nav>
          </div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="flex h-16 shrink-0 items-center justify-between border-b border-border bg-white px-4 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              aria-label="Open navigation menu"
              onClick={() => setMobileOpen(true)}
              className="rounded-lg border border-border p-2 hover:bg-sage-50 lg:hidden"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div>
              <h1 className="text-base font-semibold tracking-tight text-foreground sm:text-lg">
                {NAV_ITEMS.find((i) => i.id === activePage)?.label}
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {isCallActive && (
              <Badge className="border-emerald-200 bg-emerald-50 text-emerald-800 gap-1.5">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-600 animate-pulse" />
                Live Call Active
              </Badge>
            )}
            <Badge variant="outline" className="hidden sm:inline-flex text-[11px] font-normal text-muted-foreground">
              Demo Workspace Isolated
            </Badge>
          </div>
        </header>

        {coldStarting && (
          <div className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-center text-xs text-amber-900">
            Free-tier backend is waking up from idle sleep (this usually takes 30–60 seconds on Render Free). Thanks for waiting!
          </div>
        )}

        <main className="flex-1 p-4 lg:p-8 max-w-7xl w-full mx-auto">{children}</main>
      </div>
    </div>
  )
}
