import './App.css'
import { Link, Navigate, Route, Routes } from 'react-router-dom'

import DashboardPage from './pages/DashboardPage'
import TrendsPage from './pages/TrendsPage'

function App() {
  return (
    <div className="app-shell">
      <header className="app-header">
        <h1>Maintenance Predictor</h1>
        <nav className="nav">
          <Link className="nav-link" to="/dashboard">
            Dashboard
          </Link>
          <Link className="nav-link" to="/trends">
            Trends
          </Link>
        </nav>
      </header>

      <Routes>
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/trends" element={<TrendsPage />} />
      </Routes>
    </div>
  )
}

export default App
