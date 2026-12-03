import { createContext, useContext } from 'react'
import type { User } from '../types/api'

export interface Auth {
  user: User | null
  loading: boolean
  /** Set when a stored session could not be checked, for example if the server is down. */
  error: string | null
  login: (email: string, password: string) => Promise<void>
  logout: () => void
  setUser: (user: User) => void
}

export const AuthContext = createContext<Auth | null>(null)

export function useAuth(): Auth {
  const auth = useContext(AuthContext)
  if (!auth) throw new Error('AuthProvider is missing')
  return auth
}
