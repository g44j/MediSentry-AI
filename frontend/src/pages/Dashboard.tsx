import type { ReactNode } from 'react'
import { Link, useOutletContext } from 'react-router-dom'
import {
  Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import {
  AlertTriangle, ArrowLeftRight, Building2, CalendarClock, Pill, ShoppingCart, TrendingDown,
} from 'lucide-react'
import type { IntelligenceReport, RiskLevel } from '../api/types'

const RISK_COLORS: Record<RiskLevel, string> = {
  critical: '#dc2626',
  high: '#ea580c',
  medium: '#f59e0b',
  low: '#0d9488',
  unknown: '#94a3b8',
}
const LEVELS = Object.keys(RISK_COLORS) as RiskLevel[]

function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="min-w-0 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <h2 className="mb-3 font-semibold text-slate-900">{title}</h2>
      {children}
    </section>
  )
}

export default function Dashboard() {
  const { report, search } = useOutletContext<{ report: IntelligenceReport; search: string }>()
  const { stockout, expiry, redistribution, procurement } = report

  const query = search.trim().toLowerCase()
  const matches = (...names: string[]) => names.join(' ').toLowerCase().includes(query)

  const facilities = [...new Map(stockout.map((s) => [s.facility_code, s.facility_name]))]
  const medicines = [...new Map(stockout.map((s) => [s.medicine_code, s.medicine_name]))]
  const countRisk = (level: RiskLevel) => stockout.filter((s) => s.risk_level === level).length
  const expiringSoon = expiry.batches.filter((b) => b.days_to_expiry >= 0 && b.days_to_expiry <= 90)
  const transfers = redistribution.flatMap((o) => o.transfers)

  const metrics = [
    { label: 'Healthcare facilities', value: facilities.length, icon: Building2, to: '/facilities', tone: 'text-blue-600' },
    { label: 'Medicines monitored', value: medicines.length, icon: Pill, to: '/facilities', tone: 'text-blue-600' },
    { label: 'Critical stockout alerts', value: countRisk('critical'), icon: AlertTriangle, to: '/stockout', tone: 'text-red-600' },
    { label: 'High-risk stock records', value: countRisk('high'), icon: TrendingDown, to: '/stockout', tone: 'text-orange-600' },
    { label: 'Batches expiring in 90 days', value: expiringSoon.length, icon: CalendarClock, to: '/expiry', tone: 'text-amber-600' },
    { label: 'Recommended transfers', value: transfers.length, icon: ArrowLeftRight, to: '/redistribution', tone: 'text-teal-600' },
    { label: 'Procurement requirements', value: procurement.length, icon: ShoppingCart, to: '/procurement', tone: 'text-blue-600' },
  ]

  const health = [
    { name: 'No usable stock', color: '#dc2626', value: stockout.filter((s) => s.current_stock <= 0).length },
    { name: 'Below safety stock', color: '#ea580c', value: stockout.filter((s) => s.current_stock > 0 && s.current_stock < s.safety_stock).length },
    { name: 'Below reorder level', color: '#f59e0b', value: stockout.filter((s) => s.current_stock > 0 && s.current_stock >= s.safety_stock && s.current_stock < s.reorder_level).length },
    { name: 'Healthy', color: '#0d9488', value: stockout.filter((s) => s.current_stock > 0 && s.current_stock >= s.safety_stock && s.current_stock >= s.reorder_level).length },
  ]

  const riskData = LEVELS.map((level) => ({ level, records: countRisk(level) }))

  const expiryData = [
    { name: 'Expired', min: -Infinity, max: -1 },
    { name: '0-30 days', min: 0, max: 30 },
    { name: '31-90 days', min: 31, max: 90 },
    { name: '91-180 days', min: 91, max: 180 },
    { name: 'Over 180', min: 181, max: Infinity },
  ].map(({ name, min, max }) => ({
    name,
    batches: expiry.batches.filter((b) => b.days_to_expiry >= min && b.days_to_expiry <= max).length,
  }))

  const facilityData = facilities.map(([code, name]) => {
    const rows = stockout.filter((s) => s.facility_code === code)
    return {
      name,
      ...Object.fromEntries(LEVELS.map((l) => [l, rows.filter((r) => r.risk_level === l).length])),
    }
  })

  const alerts = stockout
    .filter((s) => s.risk_level === 'critical' || s.risk_level === 'high')
    .filter((s) => matches(s.facility_name, s.medicine_name))
    .sort(
      (a, b) =>
        LEVELS.indexOf(a.risk_level) - LEVELS.indexOf(b.risk_level) ||
        (a.days_until_stockout ?? Infinity) - (b.days_until_stockout ?? Infinity),
    )
    .slice(0, 6)

  const actions = [
    ...transfers
      .filter((t) => matches(t.donor_name, t.recipient_name, t.medicine_name))
      .slice(0, 3)
      .map((t) => ({
        type: 'Transfer',
        to: '/redistribution',
        text: `${t.quantity.toLocaleString()} ${t.unit}(s) of ${t.medicine_name}: ${t.donor_name} to ${t.recipient_name}`,
      })),
    ...procurement
      .filter((p) => matches(p.facility_name, p.medicine_name))
      .slice(0, 3)
      .map((p) => ({
        type: 'Procure',
        to: '/procurement',
        text: `${p.order_quantity.toLocaleString()} ${p.unit}(s) of ${p.medicine_name} for ${p.facility_name}`,
      })),
  ]

  const availability = medicines
    .map(([code, name]) => {
      const rows = stockout.filter((s) => s.medicine_code === code)
      return {
        code,
        name,
        unit: rows[0].unit,
        stock: rows.reduce((sum, r) => sum + r.current_stock, 0),
        atRisk: rows.filter((r) => r.risk_level === 'critical' || r.risk_level === 'high').length,
        sites: rows.length,
      }
    })
    .filter((m) => matches(m.name))
    .sort((a, b) => b.atRisk - a.atRisk)

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {metrics.map(({ label, value, icon: Icon, to, tone }) => (
          <Link key={label} to={to} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm hover:border-blue-400">
            <Icon className={`mb-2 h-5 w-5 ${tone}`} />
            <p className="text-2xl font-bold text-slate-900">{value}</p>
            <p className="text-sm text-slate-500">{label}</p>
          </Link>
        ))}
      </div>

      <div className="grid gap-5 xl:grid-cols-3">
        <Card title="Inventory health">
          <ResponsiveContainer width="100%" height={260}>
            <PieChart>
              <Pie data={health} dataKey="value" nameKey="name" innerRadius={55} outerRadius={85}>
                {health.map((h) => <Cell key={h.name} fill={h.color} />)}
              </Pie>
              <Tooltip />
              <Legend />
            </PieChart>
          </ResponsiveContainer>
        </Card>
        <Card title="Stockout risk distribution">
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={riskData}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="level" fontSize={12} />
              <YAxis allowDecimals={false} fontSize={12} />
              <Tooltip />
              <Bar dataKey="records">
                {riskData.map((r) => <Cell key={r.level} fill={RISK_COLORS[r.level]} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </Card>
        <Card title="Batches by time to expiry">
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={expiryData}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="name" fontSize={11} />
              <YAxis allowDecimals={false} fontSize={12} />
              <Tooltip />
              <Bar dataKey="batches" fill="#2563eb" />
            </BarChart>
          </ResponsiveContainer>
        </Card>
      </div>

      <Card title="Facility comparison (medicines by risk level)">
        <ResponsiveContainer width="100%" height={360}>
          <BarChart data={facilityData} layout="vertical">
            <XAxis type="number" allowDecimals={false} fontSize={12} />
            <YAxis type="category" dataKey="name" width={230} fontSize={12} />
            <Tooltip />
            <Legend />
            {LEVELS.map((l) => <Bar key={l} dataKey={l} stackId="risk" fill={RISK_COLORS[l]} />)}
          </BarChart>
        </ResponsiveContainer>
      </Card>

      <div className="grid gap-5 xl:grid-cols-2">
        <Card title="Priority alerts">
          {alerts.length === 0 && <p className="text-sm text-slate-500">No matching alerts.</p>}
          <ul className="divide-y divide-slate-100">
            {alerts.map((a) => (
              <li key={a.facility_code + a.medicine_code} className="flex items-center gap-3 py-2.5 text-sm">
                <span className="rounded px-2 py-0.5 text-xs font-semibold uppercase text-white" style={{ background: RISK_COLORS[a.risk_level] }}>
                  {a.risk_level}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="font-medium">{a.medicine_name}</p>
                  <p className="text-slate-500">{a.facility_name}</p>
                </div>
                <span className="text-slate-600">
                  {a.days_until_stockout === null ? 'No stockout projected' : `${a.days_until_stockout.toFixed(1)} days left`}
                </span>
              </li>
            ))}
          </ul>
        </Card>
        <Card title="Recommended actions (need human approval)">
          {actions.length === 0 && <p className="text-sm text-slate-500">No matching actions.</p>}
          <ul className="divide-y divide-slate-100">
            {actions.map((a, i) => (
              <li key={i} className="py-2.5 text-sm">
                <Link to={a.to} className="hover:text-blue-700">
                  <span className="mr-2 font-semibold text-blue-700">{a.type}</span>
                  {a.text}
                </Link>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card title="Network-wide medicine availability">
        <div className="max-h-96 overflow-auto">
          <table className="w-full text-left text-sm">
            <thead className="sticky top-0 bg-white text-slate-500">
              <tr>
                <th className="py-2">Medicine</th>
                <th>Usable stock</th>
                <th>Facilities at critical or high risk</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {availability.map((m) => (
                <tr key={m.code}>
                  <td className="py-2">{m.name}</td>
                  <td>{m.stock.toLocaleString()} {m.unit}(s)</td>
                  <td className={m.atRisk > 0 ? 'font-semibold text-red-600' : 'text-teal-700'}>
                    {m.atRisk} of {m.sites}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}