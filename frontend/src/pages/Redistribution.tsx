import { useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { ArrowRight } from 'lucide-react'
import type { IntelligenceReport } from '../api/types'

const num = (n: number) => Math.round(n).toLocaleString()

export default function Redistribution() {
  const { report, search } = useOutletContext<{ report: IntelligenceReport; search: string }>()
  const [decisions, setDecisions] = useState<Record<string, 'Approved' | 'Rejected' | undefined>>({})

  const words = search.toLowerCase().split(/\s+/).filter(Boolean)
  const matches = (text: string) => words.every((w) => text.toLowerCase().includes(w))
  const transfers = report.redistribution
    .flatMap((o) => o.transfers)
    .filter((t) => matches(`${t.medicine_name} ${t.donor_name} ${t.recipient_name}`))
  const unresolved = report.redistribution
    .filter((o) => o.remaining_shortage > 0)
    .filter((o) => matches(`${o.medicine_name} ${o.recipient_name}`))

  return (
    <div className="space-y-5">
      <p className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-800">
        Demonstration-only approval: no transfer is executed, inventory is not changed, and choices are
        cleared when you leave this page.
      </p>

      {transfers.length === 0 && <p className="text-slate-500">No matching transfer recommendations.</p>}
      <div className="grid gap-5 xl:grid-cols-2">
        {transfers.map((t) => {
          const key = `${t.medicine_code}-${t.donor_code}-${t.recipient_code}`
          const decision = decisions[key]
          const decide = (value?: 'Approved' | 'Rejected') => setDecisions({ ...decisions, [key]: value })
          return (
            <article key={key} className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 text-sm shadow-sm">
              <div>
                <h2 className="text-base font-semibold text-slate-900">{t.medicine_name}</h2>
                <p className="flex flex-wrap items-center gap-2">
                  {t.donor_name} <ArrowRight className="h-4 w-4 text-blue-600" /> {t.recipient_name}
                </p>
              </div>
              <dl className="grid grid-cols-3 gap-3">
                {[
                  ['Quantity', `${num(t.quantity)} ${t.unit}(s)`],
                  ['Donor stock after', num(t.donor_stock_after)],
                  ['Donor safety stock', num(t.donor_safety_stock)],
                  ['Transport', `${t.transport_days} day(s)`],
                  ['Expected arrival', t.expected_arrival_date],
                  ['Before stockout?', t.arrives_before_stockout === null ? 'Not applicable' : t.arrives_before_stockout ? 'Yes' : 'No'],
                ].map(([label, value]) => (
                  <div key={label}>
                    <dt className="text-slate-500">{label}</dt>
                    <dd className="font-semibold">{value}</dd>
                  </div>
                ))}
              </dl>
              <ul className="rounded-lg bg-slate-50 p-3">
                {t.batches.map((b) => (
                  <li key={b.batch_number}>
                    Batch {b.batch_number}: {num(b.quantity)} units, expires {b.expiry_date} (
                    {b.days_to_expiry_at_arrival} days left on arrival)
                  </li>
                ))}
              </ul>
              <p className="text-slate-600">{t.explanation}</p>
              {t.rejected_batches.length > 0 && (
                <details>
                  <summary className="cursor-pointer text-blue-700">Batches not used</summary>
                  {t.rejected_batches.map((b) => (
                    <p key={b.batch_number}>{b.batch_number}: {b.reason}</p>
                  ))}
                </details>
              )}
              {decision ? (
                <p className="font-semibold">
                  {decision} (demo only){' '}
                  <button onClick={() => decide()} className="ml-2 text-blue-700 underline">Undo</button>
                </p>
              ) : (
                <div className="flex gap-2">
                  <button onClick={() => decide('Approved')} className="rounded-lg bg-teal-600 px-4 py-2 text-white">
                    Approve (demo)
                  </button>
                  <button onClick={() => decide('Rejected')} className="rounded-lg border border-slate-300 px-4 py-2">
                    Reject (demo)
                  </button>
                </div>
              )}
            </article>
          )
        })}
      </div>

      {unresolved.length > 0 && (
        <section className="rounded-xl border border-slate-200 bg-white p-5 text-sm">
          <h2 className="mb-3 text-base font-semibold">Shortages the network cannot fully cover</h2>
          {unresolved.map((o) => (
            <details key={o.medicine_code + o.recipient_code} className="border-t border-slate-100 py-2">
              <summary className="cursor-pointer">
                <b>{o.medicine_name}</b> at {o.recipient_name}: {num(o.remaining_shortage)} {o.unit}(s) still short
              </summary>
              <p className="my-2">{o.explanation}</p>
              {o.rejected_donors.map((d) => (
                <p key={d.facility_code} className="text-slate-500">{d.facility_name}: {d.reason}</p>
              ))}
            </details>
          ))}
        </section>
      )}
    </div>
  )
}