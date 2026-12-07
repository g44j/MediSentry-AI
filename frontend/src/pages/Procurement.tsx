import { useOutletContext } from 'react-router-dom'
import DataTable from '../components/DataTable'
import type { IntelligenceReport, ProcurementRecommendation } from '../api/types'

const num = (n: number) => Math.round(n).toLocaleString()

export default function Procurement() {
  const { report, search } = useOutletContext<{ report: IntelligenceReport; search: string }>()

  const stock = (p: ProcurementRecommendation) =>
    report.stockout.find((s) => s.facility_code === p.facility_code && s.medicine_code === p.medicine_code)
      ?.current_stock ?? 0
  const outcome = (p: ProcurementRecommendation) =>
    report.redistribution.find((o) => o.recipient_code === p.facility_code && o.medicine_code === p.medicine_code)
  const surplus = (p: ProcurementRecommendation) =>
    outcome(p)?.feasible_donors.reduce((sum, d) => sum + d.feasible_quantity, 0) ?? 0

  return (
    <div className="space-y-4">
      <p className="rounded-lg border border-blue-200 bg-blue-50 p-3 text-sm text-blue-800">
        These are recommendations that need human approval. No purchase order is created.
      </p>
      <DataTable<ProcurementRecommendation>
        rows={report.procurement}
        search={search}
        searchText={(p) => `${p.facility_name} ${p.medicine_name} ${p.supplier_name ?? ''}`}
        rowKey={(p) => p.facility_code + p.medicine_code}
        filters={[
          { label: 'Facility', get: (p) => p.facility_name },
          { label: 'Medicine', get: (p) => p.medicine_name },
        ]}
        columns={[
          { header: 'Facility', value: (p) => p.facility_name },
          { header: 'Medicine', value: (p) => p.medicine_name },
          { header: 'Current stock', value: stock, render: (p) => num(stock(p)) },
          { header: 'Required', value: (p) => p.quantity_needed, render: (p) => num(p.quantity_needed) },
          { header: 'Network can give', value: surplus, render: (p) => num(surplus(p)) },
          { header: 'Purchase', value: (p) => p.order_quantity, render: (p) => <b>{num(p.order_quantity)}</b> },
          { header: 'Supplier', value: (p) => p.supplier_name ?? 'None available' },
          { header: 'Lead time', value: (p) => p.lead_time_days ?? 9999, render: (p) => (p.lead_time_days === null ? '-' : `${p.lead_time_days} days`) },
          { header: 'Est. cost', value: (p) => p.estimated_cost ?? 0, render: (p) => (p.estimated_cost === null ? '-' : num(p.estimated_cost)) },
        ]}
        detail={(p) => (
          <div className="space-y-2">
            <p>{p.explanation}</p>
            <p>Covered by recommended transfers: {num(outcome(p)?.total_transferred ?? 0)} {p.unit}(s).</p>
            {p.arrives_before_stockout === false && (
              <p className="font-semibold text-red-700">Warning: delivery is expected after the predicted stockout.</p>
            )}
            <p className="font-semibold">Supplier options</p>
            {p.options.map((o) => (
              <p key={o.supplier_code}>
                {o.supplier_name}: {o.lead_time_days} days, reliability {o.reliability_score}, unit price{' '}
                {o.unit_price}, minimum order {num(o.minimum_order_quantity)}
              </p>
            ))}
          </div>
        )}
      />
    </div>
  )
}