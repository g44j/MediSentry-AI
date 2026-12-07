import { useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import {
  ArrowLeftRight, Bell, Building2, CalendarClock, CircleUser, FlaskConical,
  LayoutDashboard, Search, ShieldPlus, ShoppingCart, TrendingDown,
} from 'lucide-react'
import type { IntelligenceReport } from '../api/types'

const NAV = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/stockout', label: 'Stockout Intelligence', icon: TrendingDown },
  { to: '/expiry', label: 'Expiry Intelligence', icon: CalendarClock },
  { to: '/redistribution', label: 'Smart Redistribution', icon: ArrowLeftRight },
  { to: '/procurement', label: 'Procurement Planning', icon: ShoppingCart },
  { to: '/facilities', label: 'Facilities and Inventory', icon: Building2 },
  { to: '/simulator', label: 'What-if Simulator', icon: FlaskConical },
]

export default function Layout({ report }: { report: IntelligenceReport }) {
  const [search, setSearch] = useState('')
  const { pathname } = useLocation()
  const title = NAV.find((item) => item.to === pathname)?.label ?? 'MediSentry AI'
  const critical = report.summary.risk_critical ?? 0

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-800">
      <aside className="w-20 shrink-0 bg-slate-950 text-slate-300 lg:w-64">
        <div className="sticky top-0 p-4">
          <div className="mb-8 flex items-center gap-3">
            <ShieldPlus className="h-9 w-9 shrink-0 text-teal-400" />
            <div className="hidden lg:block">
              <p className="font-bold text-white">MediSentry AI</p>
              <p className="text-xs text-slate-400">Supply intelligence</p>
            </div>
          </div>
          <nav className="space-y-1">
            {NAV.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end
                title={label}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm ${
                    isActive ? 'bg-blue-600 text-white' : 'hover:bg-slate-800'
                  }`
                }
              >
                <Icon className="h-5 w-5 shrink-0" />
                <span className="hidden lg:inline">{label}</span>
              </NavLink>
            ))}
          </nav>
        </div>
      </aside>

      <div className="min-w-0 flex-1">
        <header className="flex flex-wrap items-center gap-4 border-b border-slate-200 bg-white px-6 py-4">
          <div className="mr-auto">
            <h1 className="text-xl font-semibold text-slate-900">{title}</h1>
            <p className="text-xs text-slate-500">Simulated data as of {report.as_of}</p>
          </div>
          <label className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2">
            <Search className="h-4 w-4 text-slate-400" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search medicine or facility"
              className="w-56 text-sm outline-none"
            />
          </label>
          <div className="relative" title={`${critical} critical stockout risks`}>
            <Bell className="h-5 w-5 text-slate-600" />
            {critical > 0 && (
              <span className="absolute -right-2 -top-2 rounded-full bg-red-600 px-1.5 text-xs text-white">
                {critical}
              </span>
            )}
          </div>
          <div className="flex items-center gap-2 text-sm">
            <CircleUser className="h-7 w-7 text-slate-500" />
            Demo user
          </div>
        </header>
        <main className="p-6">
          <Outlet context={{ report, search }} />
        </main>
      </div>
    </div>
  )
}