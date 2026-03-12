import { useEffect, useState } from 'react'

type LogItem = {
  id: number
  timestamp: string
  machine_id: string
  temperature: number
  vibration: number
  status: string
}

type RiskItem = {
  id: number
  machine_id: string
  risk_level: 'low' | 'medium' | 'high'
  reason: string
  affected_sensors: string
}

type Assessment = {
  id: number
  created_at: string | null
  validation_status: string
  notes: string | null
  items: RiskItem[]
}

const API_BASE = 'http://127.0.0.1:8000'

export default function DashboardPage() {
  const [logs, setLogs] = useState<LogItem[]>([])
  const [logsLoading, setLogsLoading] = useState(false)
  const [logsError, setLogsError] = useState<string | null>(null)

  const [latestAssessment, setLatestAssessment] = useState<Assessment | null>(null)
  const [assessmentLoading, setAssessmentLoading] = useState(false)
  const [assessmentError, setAssessmentError] = useState<string | null>(null)

  const [uploading, setUploading] = useState(false)
  const [uploadMessage, setUploadMessage] = useState<string | null>(null)

  const fetchLogs = async () => {
    try {
      setLogsLoading(true)
      setLogsError(null)
      const pageSize = 500
      let page = 1
      let all: LogItem[] = []

      while (true) {
        const res = await fetch(`${API_BASE}/api/logs?page=${page}&page_size=${pageSize}`)
        if (!res.ok) throw new Error(`Failed to fetch logs (${res.status})`)
        const data = await res.json()
        const items: LogItem[] = data.items ?? []
        all = all.concat(items)

        if (items.length < pageSize) break
        page += 1
      }

      setLogs(all)
    } catch (err: any) {
      setLogsError(err.message ?? 'Failed to load logs')
    } finally {
      setLogsLoading(false)
    }
  }

  const fetchLatestAssessment = async () => {
    try {
      setAssessmentLoading(true)
      setAssessmentError(null)
      const res = await fetch(`${API_BASE}/api/ai/latest`)
      if (!res.ok) {
        if (res.status === 404) {
          setLatestAssessment(null)
          return
        }
        throw new Error(`Failed to fetch assessment (${res.status})`)
      }
      const data = await res.json()
      setLatestAssessment(data)
    } catch (err: any) {
      setAssessmentError(err.message ?? 'Failed to load health status')
    } finally {
      setAssessmentLoading(false)
    }
  }

  const runAnalysis = async () => {
    try {
      setAssessmentLoading(true)
      setAssessmentError(null)
      const res = await fetch(`${API_BASE}/api/ai/analyze`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({}),
      })
      const data = await res.json()
      if (!res.ok) {
        throw new Error(data.error ?? 'Analysis failed')
      }
      setLatestAssessment(data)
    } catch (err: any) {
      setAssessmentError(err.message ?? 'Failed to run analysis')
    } finally {
      setAssessmentLoading(false)
    }
  }

  const handleUpload: React.ChangeEventHandler<HTMLInputElement> = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    try {
      setUploading(true)
      setUploadMessage(null)
      const form = new FormData()
      form.append('file', file)
      const res = await fetch(`${API_BASE}/api/logs/upload`, {
        method: 'POST',
        body: form,
      })
      const data = await res.json()
      if (!res.ok) {
        throw new Error(data.error ?? 'Upload failed')
      }
      setUploadMessage(
        `Uploaded: inserted=${data.inserted}, skipped=${data.skipped}, errors=${data.errors}`,
      )
      fetchLogs()
    } catch (err: any) {
      setUploadMessage(err.message ?? 'Upload failed')
    } finally {
      setUploading(false)
      e.target.value = ''
    }
  }

  useEffect(() => {
    fetchLogs()
    fetchLatestAssessment()
  }, [])

  return (
    <main className="layout">
      <section className="left-pane">
        <div className="card">
          <h2>Upload Logs CSV</h2>
          <p className="muted">
            Expected headers: timestamp, machine_id, temperature, vibration, status
          </p>
          <input type="file" accept=".csv" onChange={handleUpload} disabled={uploading} />
          {uploadMessage && <p className="status-text">{uploadMessage}</p>}
        </div>

        <div className="card">
          <div className="card-header">
            <h2>Raw Logs</h2>
            <button onClick={fetchLogs} disabled={logsLoading}>
              Refresh
            </button>
          </div>
          {logsLoading && <p>Loading logs…</p>}
          {logsError && <p className="error-text">{logsError}</p>}
          {!logsLoading && !logsError && (
            <div className="table-wrapper">
              <table>
                <thead>
                  <tr>
                    <th>Timestamp</th>
                    <th>Machine</th>
                    <th>Temp</th>
                    <th>Vibration</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {logs.map((log) => (
                    <tr key={log.id}>
                      <td>{log.timestamp}</td>
                      <td>{log.machine_id}</td>
                      <td>{log.temperature.toFixed(1)}</td>
                      <td>{log.vibration.toFixed(3)}</td>
                      <td>{log.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {logs.length === 0 && <p className="muted">No logs loaded yet.</p>}
            </div>
          )}
        </div>
      </section>

      <section className="right-pane">
        <div className="card">
          <div className="card-header">
            <h2>Health Status</h2>
            <button onClick={runAnalysis} disabled={assessmentLoading}>
              Run AI Assessment
            </button>
          </div>
          {assessmentLoading && <p>Running analysis…</p>}
          {assessmentError && <p className="error-text">{assessmentError}</p>}
          {!assessmentLoading && !assessmentError && (
            <>
              {!latestAssessment && <p className="muted">No assessment yet.</p>}
              {latestAssessment && (
                <div>
                  <p className="muted">
                    Last updated:{' '}
                    {latestAssessment.created_at
                      ? new Date(latestAssessment.created_at).toLocaleString()
                      : 'N/A'}
                  </p>
                  <p>
                    Validation:{' '}
                    <span className={`pill pill-${latestAssessment.validation_status}`}>
                      {latestAssessment.validation_status}
                    </span>
                  </p>
                  {latestAssessment.notes && (
                    <p className="error-text">Notes: {latestAssessment.notes}</p>
                  )}
                  <h3>Top 3 At-Risk Machines</h3>
                  <p className="muted">
                    The badge shows the <strong>risk level</strong>. The chips below each machine are
                    the <strong>risk drivers</strong> (affected sensors) the AI used in its
                    assessment.
                  </p>
                  <ul className="risk-list">
                    {latestAssessment.items.slice(0, 3).map((item) => (
                      <li key={item.id} className="risk-item">
                        <div className="risk-header">
                          <span className="machine-id">{item.machine_id}</span>
                          <span className={`pill pill-${item.risk_level}`} title="Risk level assigned by the AI">
                            Risk: {item.risk_level.toUpperCase()}
                          </span>
                        </div>
                        <p className="reason">{item.reason}</p>
                        <div className="sensors" aria-label="Risk drivers (affected sensors)">
                          <span className="muted" style={{ marginRight: '0.35rem' }}>
                            Drivers:
                          </span>
                          {JSON.parse(item.affected_sensors).map((s: string) => (
                            <span key={s} className="sensor-chip" title="Sensor contributing to risk">
                              {s}
                            </span>
                          ))}
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </>
          )}
        </div>
      </section>
    </main>
  )
}

