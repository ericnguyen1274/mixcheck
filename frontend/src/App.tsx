import { lazy, Suspense, type ReactNode } from 'react'
import { Link, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { Loading } from './components/ui'
import { useAuth } from './hooks/auth-context'
import { AppLayout } from './layouts/AppLayout'
import { AuthPage } from './pages/AuthPage'
import { DashboardPage } from './pages/DashboardPage'
import { HistoryPage } from './pages/HistoryPage'
import { SettingsPage } from './pages/SettingsPage'
import { AnalyzePage } from './pages/AnalyzePage'

// The chart and waveform libraries are loaded only when needed.
const TrackPage = lazy(() => import('./pages/TrackPage').then((m) => ({ default: m.TrackPage })))
const ComparePage = lazy(() =>
  import('./pages/ComparePage').then((m) => ({ default: m.ComparePage })),
)

function RequireUser({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) return <Loading />
  if (!user) {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />
  }
  return children
}

function NotFound() {
  return (
    <p className="card">
      That page does not exist.{' '}
      <Link to="/" className="link">
        Go to the dashboard.
      </Link>
    </p>
  )
}

export function App() {
  const location = useLocation()
  return (
    <Suspense fallback={<Loading />}>
      <Routes>
        <Route path="/login" element={<AuthPage key="login" mode="login" />} />
        <Route path="/register" element={<AuthPage key="register" mode="register" />} />
        <Route
          element={
            <RequireUser>
              <AppLayout />
            </RequireUser>
          }
        >
          <Route index element={<DashboardPage />} />
          <Route path="analyze" element={<AnalyzePage />} />
          <Route path="analyze/:trackId" element={<TrackPage key={location.pathname} />} />
          <Route path="upload" element={<Navigate to="/analyze" replace />} />
          {/* A new key resets page state when moving between tracks. */}
          <Route path="tracks/:trackId" element={<TrackPage key={location.pathname} />} />
          <Route path="compare" element={<ComparePage />} />
          <Route path="history" element={<HistoryPage />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </Suspense>
  )
}
