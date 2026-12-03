import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, SIGNED_OUT, token } from '../services/api'
import type { User } from '../types/api'
import { AuthContext } from './auth-context'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(() => token.get() !== null)
  const [error, setError] = useState<string | null>(null)

  const logout = useCallback(() => {
    token.set(null)
    setUser(null)
  }, [])

  useEffect(() => {
    if (token.get()) {
      api
        .me()
        .then(setUser, (failure: Error) => setError(failure.message))
        .finally(() => setLoading(false))
    }
    window.addEventListener(SIGNED_OUT, logout)
    return () => window.removeEventListener(SIGNED_OUT, logout)
  }, [logout])

  const login = useCallback(async (email: string, password: string) => {
    const response = await api.login(email, password)
    token.set(response.access_token)
    setUser(await api.me())
    setError(null)
  }, [])

  const value = useMemo(
    () => ({ user, loading, error, login, logout, setUser }),
    [user, loading, error, login, logout],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
