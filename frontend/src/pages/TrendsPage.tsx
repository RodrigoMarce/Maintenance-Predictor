import { useEffect, useMemo, useState } from 'react'

type AssessmentSummary = {
  id: number
  created_at: string | null
  time_window_start: string | null
  time_window_end: string | null
  validation_status: string
  notes: string | null
}

type RiskItem = {
  id: number
  machine_id: string
  risk_level: 'low' | 'medium' | 'high'
  reason: string
  affected_sensors: string
}

type AssessmentDetail = {
  id: number
  created_at: string | null
  time_window_start: string | null
  time_window_end: string | null
  validation_status: string
  notes: string | null
  items: RiskItem[]
}

const API_BASE = 'http://127.0.0.1:8000'

export default function TrendsPage() {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [assessments, setAssessments] = useState<AssessmentSummary[]>([])
  const [selectedId, setSelectedId] = useState<number | null>(null)

  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState<string | null>(null)
  const [detail, setDetail] = useState<AssessmentDetail | null>(null)

  const selectedSummary = useMemo(
    () => assessments.find((a) => a.id === selectedId) ?? null,
    [assessments, selectedId],
  )

  const fetchAssessments = async () => {
    try {
      setLoading(true)
      setError(null)
      const res = await fetch(`${API_BASE}/api/trends?page_size=50`)
      if (!res.ok) throw new Error(`Failed to load trends (${res.status})`)
      const data = await res.json()
      setAssessments(data.items ?? [])
      if (!selectedId && data.items?.length) setSelectedId(data.items[0].id)
    } catch (err: any) {
      setError(err.message ?? 'Failed to load trends')
    } finally {
      setLoading(false)
    }
  }

  const fetchDetail = async (id: number) => {
    try {
      setDetailLoading(true)
      setDetailError(null)
      const res = await fetch(`${API_BASE}/api/trends/${id}`)
      if (!res.ok) throw new Error(`Failed to load assessment (${res.status})`)
      const data = await res.json()
      setDetail(data)
    } catch (err: any) {
      setDetailError(err.message ?? 'Failed to load assessment')
      setDetail(null)
    } finally {
      setDetailLoading(false)
    }
  }

  useEffect(() => {
    fetchAssessments()
  }, [])

  useEffect(() => {
    if (selectedId) fetchDetail(selectedId)
  }, [selectedId])

  return (
    <main className="layout">
      <section className="left-pane">
        <div className="card">
          <div className="card-header">
            <h2>Trends</h2>
            <button onClick={fetchAssessments} disabled={loading}>
              Refresh
            </button>
          </div>
          <p className="muted">
            Assessments are saved to SQLite when you run “AI Assessment” on the Dashboard.
          </p>
          {loading && <p>Loading assessments…</p>}
          {error && <p className="error-text">{error}</p>}

          {!loading && !error && (
            <div className="table-wrapper" style={{ maxHeight: 360 }}>
              <table>
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Created</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {assessments.map((a) => (
                    <tr
                      key={a.id}
                      onClick={() => setSelectedId(a.id)}
                      className={a.id === selectedId ? 'row-selected' : undefined}
                      style={{ cursor: 'pointer' }}
                      title="Click to view details"
                    >
                      <td>{a.id}</td>
                      <td>{a.created_at ? new Date(a.created_at).toLocaleString() : 'N/A'}</td>
                      <td>
                        <span className={`pill pill-${a.validation_status}`}>{a.validation_status}</span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {assessments.length === 0 && (
                <p className="muted" style={{ padding: '0.75rem' }}>
                  No saved assessments yet. Run an AI Assessment on the Dashboard first.
                </p>
              )}
            </div>
          )}
        </div>
      </section>

      <section className="right-pane">
        <div className="card">
          <div className="card-header">
            <h2>Assessment Detail</h2>
            {selectedSummary && (
              <span className={`pill pill-${selectedSummary.validation_status}`}>
                {selectedSummary.validation_status}
              </span>
            )}
          </div>

          {!selectedId && <p className="muted">Select an assessment to view details.</p>}
          {detailLoading && <p>Loading detail…</p>}
          {detailError && <p className="error-text">{detailError}</p>}

          {!detailLoading && !detailError && detail && (
            <>
              <p className="muted">
                Created:{' '}
                {detail.created_at ? new Date(detail.created_at).toLocaleString() : 'N/A'}
              </p>
              {detail.time_window_start && detail.time_window_end && (
                <p className="muted">
                  Data range: {detail.time_window_start} → {detail.time_window_end}
                </p>
              )}
              {detail.notes && <p className="error-text">Notes: {detail.notes}</p>}

              <h3>At-Risk Machines (saved)</h3>
              <p className="muted">
                Each item below is persisted in SQLite. The badge is the risk level and the chips
                are the risk drivers (affected sensors).
              </p>

              <ul className="risk-list">
                {detail.items.map((item) => (
                  <li key={item.id} className="risk-item">
                    <div className="risk-header">
                      <span className="machine-id">{item.machine_id}</span>
                      <span className={`pill pill-${item.risk_level}`}>Risk: {item.risk_level.toUpperCase()}</span>
                    </div>
                    <p className="reason">{item.reason}</p>
                    <div className="sensors">
                      <span className="muted" style={{ marginRight: '0.35rem' }}>
                        Drivers:
                      </span>
                      {JSON.parse(item.affected_sensors).map((s: string) => (
                        <span key={s} className="sensor-chip">
                          {s}
                        </span>
                      ))}
                    </div>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      </section>
    </main>
  )
}

