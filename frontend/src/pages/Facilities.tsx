import { useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { Building2 } from 'lucide-react'
import DataTable from '../components/DataTable'
import type { IntelligenceReport, StockoutAssessment } from '../api/types'

const num = (n: number) => Math.round(n).toLocaleString()

export default function Facilities() {
  const { report, search } = useOutletContext<{ report: IntelligenceReport; search: string }>()
  const facilities = [...new Map(report.stockout.map((s) => [s.facility_code, s.facility_name]))]
  const [code, setCode] = useState(facilities[0]?.[0] ?? '')
  const rows = report.stockout.filter((s) => s.facility_code === code)
  const batchesFor = (medicine: string) =>
    report.expiry.batches
      .filter((b) => b.facility_code === code && b.medicine_code === medicine)
      .sort((a, b) => a.days_to_expiry - b.days_to_expiry)

  return (
    <div className="space-y-5">
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {facilities.map(([facility, name]) => {
          const stock = report.stockout.filter((s) => s.facility_code === facility)
          const atRisk = stock.filter((s) => s.risk_level === 'critical' || s.risk_level === 'high').length
          return (
            <button
              key={facility}
              onClick={() => setCode(facility)}
              aria-pressed={facility === code}
              className={`rounded-xl border bg-white p-4 text-left shadow-sm ${
                facility === code ? 'border-blue-600 ring-2 ring-blue-200' : 'border-slate-200'
              }`}
            >
              <Building2 className="mb-2 h-5 w-5 text-blue-600" />
              <p className="font-semibold">{name}</p>
              <p className="text-sm text-slate-500">{stock.length} medicines</p>
              <p className={`text-sm font-medium ${atRisk ? 'text-red-600' : 'text-teal-700'}`}>
                {atRisk} at critical or high risk
              </p>
            </button>
          )
        })}
      </div>

      <DataTable<StockoutAssessment>
        key={code}
        rows={rows}
        search={search}
        searchText={(r) => `${r.facility_name} ${r.medicine_name}`}
        rowKey={(r) => r.medicine_code}
        filters={[{ label: 'Risk', get: (r) => r.risk_level }]}
        columns={[
          { header: 'Medicine', value: (r) => r.medicine_name },
          { header: 'Usable stock', value: (r) => r.current_stock, render: (r) => `${num(r.current_stock)} ${r.unit}(s)` },
          { header: 'Expired stock', value: (r) => r.expired_stock_excluded, render: (r) => num(r.expired_stock_excluded) },
          { header: 'Safety stock', value: (r) => r.safety_stock },
          { header: 'Days left', value: (r) => r.days_until_stockout ?? 9999, render: (r) => r.days_until_stockout?.toFixed(1) ?? `${r.simulation_days}+` },
          { header: 'Risk', value: (r) => r.risk_level },
        ]}
        detail={(r) => (
          <div className="space-y-1">
            <p className="font-semibold">Batches (earliest expiry first)</p>
            {batchesFor(r.medicine_code).length === 0 && <p>No batch details available.</p>}
            {batchesFor(r.medicine_code).map((b) => (
              <p key={b.batch_number}>
                {b.batch_number}: {num(b.quantity)} {r.unit}(s), expires {b.expiry_date} ({b.days_to_expiry} days)
              </p>
            ))}
          </div>
        )}
      />
    </div>
  )
}