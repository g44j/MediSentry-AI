import { useOutletContext } from 'react-router-dom'
import DataTable from '../components/DataTable'
import type { IntelligenceReport, RiskLevel, StockoutAssessment } from '../api/types'

const ORDER: RiskLevel[] = ['critical', 'high', 'medium', 'low', 'unknown']
const BADGE: Record<RiskLevel, string> = {
  critical: 'bg-red-100 text-red-700',
  high: 'bg-orange-100 text-orange-700',
  medium: 'bg-amber-100 text-amber-700',
  low: 'bg-teal-100 text-teal-700',
  unknown: 'bg-slate-100 text-slate-600',
}
const num = (n: number) => Math.round(n).toLocaleString()

export default function Stockout() {
  const { report, search } = useOutletContext<{ report: IntelligenceReport; search: string }>()
  const rows = [...report.stockout].sort(
    (a, b) =>
      ORDER.indexOf(a.risk_level) - ORDER.indexOf(b.risk_level) ||
      (a.days_until_stockout ?? 9999) - (b.days_until_stockout ?? 9999),
  )

  return (
    <DataTable<StockoutAssessment>
      rows={rows}
      search={search}
      searchText={(r) => `${r.facility_name} ${r.medicine_name}`}
      rowKey={(r) => r.facility_code + r.medicine_code}
      filters={[
        { label: 'Facility', get: (r) => r.facility_name },
        { label: 'Medicine', get: (r) => r.medicine_name },
        { label: 'Risk', get: (r) => r.risk_level },
      ]}
      columns={[
        { header: 'Facility', value: (r) => r.facility_name },
        { header: 'Medicine', value: (r) => r.medicine_name },
        { header: 'Usable stock', value: (r) => r.current_stock, render: (r) => num(r.current_stock) },
        { header: 'Daily use', value: (r) => r.average_daily_demand, render: (r) => r.average_daily_demand.toFixed(1) },
        { header: 'Days left', value: (r) => r.days_until_stockout ?? 9999, render: (r) => r.days_until_stockout?.toFixed(1) ?? `${r.simulation_days}+` },
        { header: 'Stockout date', value: (r) => r.estimated_stockout_date ?? '9999', render: (r) => r.estimated_stockout_date ?? 'Not projected' },
        { header: 'Incoming', value: (r) => r.incoming_stock, render: (r) => num(r.incoming_stock) },
        { header: 'Safety stock', value: (r) => r.safety_stock },
        { header: 'Reorder level', value: (r) => r.reorder_level },
        {
          header: 'Risk',
          value: (r) => ORDER.indexOf(r.risk_level),
          render: (r) => (
            <span className={`rounded-full px-2.5 py-1 text-xs font-semibold uppercase ${BADGE[r.risk_level]}`}>
              {r.risk_level}
            </span>
          ),
        },
      ]}
      detail={(r) => (
        <div className="space-y-3">
          <p>{r.explanation}</p>
          <div className="flex flex-wrap gap-3">
            {r.projections.map((p) => (
              <div key={p.horizon_days} className="rounded-lg border border-slate-200 bg-white p-3">
                <p className="text-slate-500">In {p.horizon_days} days</p>
                <p className="font-semibold">{num(p.projected_stock)} projected</p>
                <p className="text-slate-500">{num(p.forecast_demand)} demand</p>
              </div>
            ))}
          </div>
          {r.incoming_shipments.map((s) => (
            <p key={s.reference}>
              Shipment {s.reference}: {num(s.quantity)} {r.unit}(s), {s.status}, counted from {s.effective_arrival_date}
            </p>
          ))}
          <p className="text-slate-500">
            Forecast: {r.forecast_method}. Expired stock excluded: {num(r.expired_stock_excluded)}.
          </p>
        </div>
      )}
    />
  )
}