import { useState, type FormEvent } from 'react'
import { ErrorNote, PageHeader } from '../components/ui'
import { useAuth } from '../hooks/auth-context'
import { useAsync } from '../hooks/useAsync'
import { api } from '../services/api'
import { formatBytes } from '../utils/format'

function useSubmit(action: (form: FormData) => Promise<void>) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [done, setDone] = useState(false)
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setBusy(true)
    setError(null)
    setDone(false)
    try {
      await action(new FormData(event.currentTarget))
      setDone(true)
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return { busy, error, done, submit }
}

export function SettingsPage() {
  const { user, setUser, logout } = useAuth()
  const stats = useAsync('stats', api.stats)
  const profile = useSubmit(async (form) =>
    setUser(await api.updateProfile(String(form.get('name')))),
  )
  const password = useSubmit(async (form) => {
    await api.changePassword(String(form.get('current')), String(form.get('next')))
    // The server has invalidated every token, including this one.
    logout()
  })
  if (!user) return null
  const used = stats.data ? stats.data.storage_bytes / stats.data.limits.quota_bytes : 0

  return (
    <>
      <PageHeader title="Settings" subtitle={user.email} />
      <form onSubmit={profile.submit} className="card flex max-w-xl flex-col gap-4">
        <h2 className="text-lg font-semibold">Profile</h2>
        <label>
          Display name
          <input
            name="name"
            required
            maxLength={80}
            defaultValue={user.display_name}
            className="field mt-1"
          />
        </label>
        {profile.error && <ErrorNote message={profile.error} />}
        {profile.done && (
          <p role="status" className="text-ok">
            Saved.
          </p>
        )}
        <button type="submit" className="btn btn-primary self-start" disabled={profile.busy}>
          Save profile
        </button>
      </form>
      <form onSubmit={password.submit} className="card flex max-w-xl flex-col gap-4">
        <h2 className="text-lg font-semibold">Password</h2>
        <label>
          Current password
          <input
            name="current"
            type="password"
            required
            maxLength={128}
            autoComplete="current-password"
            className="field mt-1"
          />
        </label>
        <label>
          New password (at least 10 characters)
          <input
            name="next"
            type="password"
            required
            minLength={10}
            maxLength={128}
            autoComplete="new-password"
            className="field mt-1"
          />
        </label>
        <p className="text-sm text-muted">Changing it signs you out everywhere.</p>
        {password.error && <ErrorNote message={password.error} />}
        <button type="submit" className="btn btn-primary self-start" disabled={password.busy}>
          Change password
        </button>
      </form>
      <section className="card flex max-w-xl flex-col gap-3">
        <h2 className="text-lg font-semibold">Storage and session</h2>
        {stats.data && (
          <>
            <p>
              {formatBytes(stats.data.storage_bytes)} of{' '}
              {formatBytes(stats.data.limits.quota_bytes)} used
            </p>
            <progress
              className="h-2 w-full accent-[#8b7cff]"
              max={1}
              value={used}
              aria-label="Storage used"
            />
          </>
        )}
        {stats.error && <ErrorNote message={stats.error} retry={stats.reload} />}
        <button type="button" className="btn btn-ghost self-start" onClick={logout}>
          Sign out
        </button>
      </section>
    </>
  )
}
