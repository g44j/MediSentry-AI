import type { IntelligenceReport } from './types'

async function getReport(url: string, signal?: AbortSignal): Promise<IntelligenceReport> {
  let response: Response
  try {
    response = await fetch(url, { signal })
  } catch {
    throw new Error('Cannot reach the application server.')
  }
  if (!response.ok) {
    throw new Error(
      `Request failed (${response.status}). Check that the backend is running and the database is seeded.`,
    )
  }
  return (await response.json()) as IntelligenceReport
}

export const fetchReport = (signal?: AbortSignal) => getReport('/api/report', signal)

export const fetchScenario = (demand: number, delay: number, reduction: number) =>
  getReport(`/api/simulate?demand_increase=${demand}&shipment_delay=${delay}&inventory_reduction=${reduction}`)