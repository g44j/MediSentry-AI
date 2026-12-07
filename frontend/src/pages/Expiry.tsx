import { useOutletContext } from 'react-router-dom'
import DataTable from '../components/DataTable'
import type { BatchExpiryAssessment, IntelligenceReport } from '../api/types'

const num = (n: number) => Math.round(n).toLocaleString()

function urgency(days: number) {
  if (days < 0) return { label: 'Expired', style: 'bg-red-100 text-red-700' }
  if (days <= 30) return { label: 'Within 30 days', style: 'bg-orange-100 text-orange-700' }
  if (days <= 90) return { label: 'Within 90 days', style: 'bg-amber-100 text-amber-700' }
  return { label: 'Over 90 days', style: 'bg-teal-100 text-teal-700' }
}

function action(b: BatchExpiryAssessment) {
  if (b.days_to_expiry < 0) return 'Quarantine and dispose per policy'
  if (Math.round(b.quantity_at_risk) <= 0) return 'Use normally (FEFO)'
  if (b.redistributable) return 'Review for redistribution'
  return 'Prioritise local use'
}

export default function Expiry() {
  const { report, search } = useOutletContext<{ report: IntelligenceReport; search: string }>()
  const { batches } = report.expiry
  const rows = [...batches].sort(
    (a, b) => b.quantity_at_risk - a.quantity_at_risk || a.days_to_expiry - b.days_to_expiry,
  )

  return (
    <DataTable<BatchExpiryAssessment>
      rows={rows}
      search={search}
      searchText={(b) => `${b.facility_name} ${b.medicine_name} ${b.batch_number}`}
      rowKey={(b) => `${b.facility_code}-${b.medicine_code}-${b.batch_number}`}
      filters={[
        { label: 'Facility', get: (b) => b.facility_name },
        { label: 'Medicine', get: (b) => b.medicine_name },
        { label: 'Urgency', get: (b) => urgency(b.days_to_expiry).label },
      ]}
      columns={[
        { header: 'Facility', value: (b) => b.facility_name },
        { header: 'Medicine', value: (b) => b.medicine_name },
        { header: 'Batch', value: (b) => b.batch_number },
        { header: 'Quantity', value: (b) => b.quantity, render: (b) => num(b.quantity) },
        { header: 'Expiry date', value: (b) => b.expiry_date },
        { header: 'Days left', value: (b) => b.days_to_expiry },
        { header: 'At risk', value: (b) => b.quantity_at_risk, render: (b) => num(b.quantity_at_risk) },
        {
          header: 'Urgency',
          value: (b) => b.days_to_expiry,
          render: (b) => (
            <span className={`whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold ${urgency(b.days_to_expiry).style}`}>
              {urgency(b.days_to_expiry).label}
            </span>
          ),
        },
        { header: 'Suggested action', value: action },
      ]}
      detail={(b) => (
        <div className="space-y-3">
          <p>{b.explanation}</p>
          <p>{b.redistribution_note}</p>
          <p>
            Expected use before expiry: {num(b.expected_consumed_before_expiry)}. Value at risk: {num(b.value_at_risk)}.
          </p>
          <div>
            <p className="font-semibold">First-expiry-first-out order at this facility</p>
            <ol className="list-inside list-decimal">
              {batches
                .filter((o) => o.facility_code === b.facility_code && o.medicine_code === b.medicine_code && o.days_to_expiry >= 0)
                .sort((x, y) => x.days_to_expiry - y.days_to_expiry)
                .map((o) => (
                  <li key={o.batch_number} className={o.batch_number === b.batch_number ? 'font-semibold text-blue-700' : ''}>
                    {o.batch_number}: {num(o.quantity)} units, expires {o.expiry_date}
                  </li>
                ))}
            </ol>
          </div>
        </div>
      )}
    />
  )
}