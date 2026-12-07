import { Fragment, useState } from 'react'
import type { ReactNode } from 'react'

export interface Column<T> {
  header: string
  value: (row: T) => string | number
  render?: (row: T) => ReactNode
}

interface Props<T> {
  rows: T[]
  columns: Column<T>[]
  filters: { label: string; get: (row: T) => string }[]
  rowKey: (row: T) => string
  search: string
  searchText: (row: T) => string
  detail: (row: T) => ReactNode
}

export default function DataTable<T>({ rows, columns, filters, rowKey, search, searchText, detail }: Props<T>) {
  const [selected, setSelected] = useState<Record<string, string>>({})
  const [sort, setSort] = useState<{ col: number; dir: number } | null>(null)
  const [open, setOpen] = useState<string | null>(null)

  const words = search.toLowerCase().split(/\s+/).filter(Boolean)
  const visible = rows.filter(
    (row) =>
      words.every((w) => searchText(row).toLowerCase().includes(w)) &&
      filters.every((f) => !selected[f.label] || f.get(row) === selected[f.label]),
  )
  if (sort) {
    const { value } = columns[sort.col]
    visible.sort((a, b) => {
      const x = value(a)
      const y = value(b)
      return x === y ? 0 : (x > y ? 1 : -1) * sort.dir
    })
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 p-4">
        {filters.map((f) => (
          <select
            key={f.label}
            aria-label={f.label}
            value={selected[f.label] ?? ''}
            onChange={(e) => setSelected({ ...selected, [f.label]: e.target.value })}
            className="max-w-64 rounded-lg border border-slate-200 px-3 py-2 text-sm"
          >
            <option value="">{f.label}: All</option>
            {[...new Set(rows.map(f.get))].sort().map((option) => (
              <option key={option}>{option}</option>
            ))}
          </select>
        ))}
        <span className="ml-auto text-sm text-slate-500">
          {visible.length} of {rows.length}
        </span>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-slate-600">
            <tr>
              {columns.map((c, i) => (
                <th key={c.header} className="px-3 py-2">
                  <button onClick={() => setSort({ col: i, dir: sort?.col === i ? -sort.dir : 1 })}>
                    {c.header} {sort?.col === i ? (sort.dir === 1 ? '▲' : '▼') : ''}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {visible.map((row) => {
              const key = rowKey(row)
              return (
                <Fragment key={key}>
                  <tr
                    onClick={() => setOpen(open === key ? null : key)}
                    className="cursor-pointer border-t border-slate-100 hover:bg-blue-50"
                  >
                    {columns.map((c, i) => {
                      const content = c.render ? c.render(row) : c.value(row)
                      return (
                        <td key={c.header} className="px-3 py-2.5">
                          {i === 0 ? <button className="text-left" aria-expanded={open === key}>{content}</button> : content}
                        </td>
                      )
                    })}
                  </tr>
                  {open === key && (
                    <tr>
                      <td colSpan={columns.length} className="bg-slate-50 px-5 py-4">{detail(row)}</td>
                    </tr>
                  )}
                </Fragment>
              )
            })}
          </tbody>
        </table>
        {visible.length === 0 && <p className="p-6 text-center text-slate-500">No matching records.</p>}
      </div>
    </div>
  )
}