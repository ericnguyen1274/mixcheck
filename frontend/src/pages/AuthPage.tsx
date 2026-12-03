import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { ErrorNote } from '../components/ui'
import { useAuth } from '../hooks/auth-context'
import { Brand } from '../layouts/AppLayout'
import { api } from '../services/api'

export function AuthPage({ mode }: { mode: 'login' | 'register' }) {
  const { user, login, error: sessionError } = useAuth()
  const location = useLocation()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const registering = mode === 'register'

  if (user) {
    const from = (location.state as { from?: string } | null)?.from
    return <Navigate to={from ?? '/'} replace />
  }

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const value = (name: string) => String(form.get(name) ?? '')
    setBusy(true)
    setError(null)
    try {
      if (registering) await api.register(value('email'), value('password'), value('name'))
      await login(value('email'), value('password'))
    } catch (failure) {
      setError((failure as Error).message)
      setBusy(false)
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center p-4">
      <div className="card w-full max-w-md !p-8">
        <Brand />
        <h1 className="mt-6 text-2xl font-bold">{registering ? 'Create account' : 'Sign in'}</h1>
        <p className="mt-1 text-muted">Measure and compare your tracks.</p>
        <form onSubmit={submit} className="mt-6 flex flex-col gap-4">
          {registering && (
            <label>
              Display name
              <input
                name="name"
                required
                maxLength={80}
                autoComplete="name"
                className="field mt-1"
              />
            </label>
          )}
          <label>
            Email
            <input
              name="email"
              type="email"
              required
              maxLength={320}
              autoComplete="email"
              className="field mt-1"
            />
          </label>
          <label>
            Password
            <input
              name="password"
              type="password"
              required
              minLength={registering ? 10 : 1}
              maxLength={128}
              autoComplete={registering ? 'new-password' : 'current-password'}
              className="field mt-1"
            />
            {registering && <span className="text-xs text-muted">At least 10 characters.</span>}
          </label>
          {(error ?? sessionError) && <ErrorNote message={(error ?? sessionError)!} />}
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? 'Please wait…' : registering ? 'Create account' : 'Sign in'}
          </button>
        </form>
        <p className="mt-5 text-muted">
          {registering ? 'Already registered? ' : 'New here? '}
          <Link className="link" to={registering ? '/login' : '/register'} state={location.state}>
            {registering ? 'Sign in' : 'Create an account'}
          </Link>
        </p>
      </div>
    </main>
  )
}
