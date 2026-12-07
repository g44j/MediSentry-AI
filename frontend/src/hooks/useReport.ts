import { useEffect, useState } from 'react'
import { fetchReport } from '../api/client'
import type { IntelligenceReport } from '../api/types'

export function useReport() {
  const [data, setData] = useState<IntelligenceReport | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    fetchReport(controller.signal)
      .then(setData)
      .catch((e: Error) => {
        if (!controller.signal.aborted) setError(e.message)
      })
    return () => controller.abort()
  }, [attempt])

  const retry = () => {
    setError(null)
    setAttempt((n) => n + 1)
  }

  return { data, error, retry }
}