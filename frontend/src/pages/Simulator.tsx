import { useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { Bar, BarChart, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { fetchScenario } from '../api/client'
import type { IntelligenceReport } from '../api/types'

const CONTROLS = [
  { label: 'Demand increase', unit: '%', max: 200 },
  { label: 'Shipment delay', unit: ' days', max: 60 },
  { label: 'Inventory reduction', unit: '%', max: 90 },
]
const days = (d: number | null) => (d === null ? 'No stockout' : d.toFixed(1))

export default function Simulator() {
  const { report, search } = useOutletContext<{ report: IntelligenceReport; search: string }>()
  const [values, setValues] = useState([25, 7, 0])
  const [result, setResult] = useState<{ data: IntelligenceReport; label: string } | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function run() {
    setLoading(true)
    setError('')
    try {
      const data = await fetchScenario(values[0], values[1], values[2])
      const label = CONTROLS.map((c, i) => `${c.label} ${values[i]}${c.unit}`).join(', ')
      setResult({ data, label })
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setLoading(false)
    }
  }

  const measures: [string, (r: IntelligenceReport) => number][] = [
    ['Critical risks', (r) => r.summary.risk_critical],
    ['High risks', (r) => r.summary.risk_high],
    ['Transfers', (r) => r.summary.transfers_recommended],
    ['Procurements', (r) => r.summary.procurement_recommendations],
  ]
  const chart = result
    ? measures.map(([name, get]) => ({ name, Current: get(report), Scenario: get(result.data) }))
    : []

  const words = search.toLowerCase().split(/\s+/).filter(Boolean)
  const changes = (result?.data.stockout ?? [])
    .map((after) => ({
      after,
      before: report.stockout.find(
        (s) => s.facility_code === after.facility_code && s.medicine_code === after.medicine_code,
      ),
    }))
    .filter(({ after }) =>
      words.every((w) => `${after.facility_name} ${after.medicine_name}`.toLowerCase().includes(w)),
    )
    .sort((a, b) => (a.after.days_until_stockout ?? 9999) - (b.after.days_until_stockout ?? 9999))
    .slice(0, 20)

  return (
    <div className="space-y-5">
      <p className="rounded-lg border border-blue-200 bg-blue-50 p-3 text-sm text-blue-800">
        Simulation only. Actual inventory is not changed.
      </p>

      <div className="grid gap-5 rounded-xl border border-slate-200 bg-white p-5 md:grid-cols-3">
        {CONTROLS.map((c, i) => (
          <label key={c.label} className="text-sm">
            {c.label}: <b>{values[i]}{c.unit}</b>
            <input
              type="range"
              min={0}
              max={c.max}
              value={values[i]}
              onChange={(e) => setValues(values.map((v, j) => (j === i ? Number(e.target.value) : v)))}
              className="mt-2 w-full"
            />
          </label>
        ))}
        <button onClick={run} disabled={loading} className="rounded-lg bg-blue-600 px-4 py-2 text-white disabled:opacity-50">
          {loading ? 'Running…' : 'Run simulation'}
        </button>
      </div>

      {error && <p className="text-red-700">{error}</p>}

      {result && (
        <>
          <section className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="mb-3 font-semibold">Current vs scenario: {result.label}</h2>
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={chart}>
                <XAxis dataKey="name" fontSize={12} />
                <YAxis allowDecimals={false} fontSize={12} />
                <Tooltip />
                <Legend />
                <Bar dataKey="Current" fill="#94a3b8" />
                <Bar dataKey="Scenario" fill="#2563eb" />
              </BarChart>
            </ResponsiveContainer>
          </section>

          <section className="overflow-x-auto rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="mb-3 font-semibold">20 most urgent records in this scenario</h2>
            <table className="w-full text-left text-sm">
              <thead className="text-slate-500">
                <tr>
                  <th className="py-2">Facility</th>
                  <th>Medicine</th>
                  <th>Days left (current → scenario)</th>
                  <th>Risk (current → scenario)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {changes.map(({ before, after }) => (
                  <tr key={after.facility_code + after.medicine_code}>
                    <td className="py-2">{after.facility_name}</td>
                    <td>{after.medicine_name}</td>
                    <td>{before ? days(before.days_until_stockout) : '-'} → {days(after.days_until_stockout)}</td>
                    <td className="capitalize">{before?.risk_level ?? '-'} → <b>{after.risk_level}</b></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </>
      )}
    </div>
  )
}