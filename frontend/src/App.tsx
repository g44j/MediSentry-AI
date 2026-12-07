import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { useReport } from './hooks/useReport'
import Dashboard from './pages/Dashboard'
import Expiry from './pages/Expiry'
import Facilities from './pages/Facilities'
import Procurement from './pages/Procurement'
import Redistribution from './pages/Redistribution'
import Simulator from './pages/Simulator'
import Stockout from './pages/Stockout'

export default function App() {
  const { data, error, retry } = useReport()

  if (error) {
    return (
      <div className="p-10 text-center">
        <p className="mb-4 text-red-700">{error}</p>
        <button onClick={retry} className="rounded-lg bg-blue-600 px-4 py-2 text-white">
          Try again
        </button>
      </div>
    )
  }
  if (!data) return <p className="p-10 text-center text-slate-500">Analysing supply network…</p>

  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout report={data} />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/stockout" element={<Stockout />} />
          <Route path="/expiry" element={<Expiry />} />
          <Route path="/redistribution" element={<Redistribution />} />
          <Route path="/procurement" element={<Procurement />} />
          <Route path="/facilities" element={<Facilities />} />
          <Route path="/simulator" element={<Simulator />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}