import { useCallback, useEffect, useState } from 'react'

interface State<T> {
  key: string
  data: T | null
  error: string | null
}

/**
 * Loads data whenever `key` changes. A slower, older request never replaces a newer one,
 * and data loaded for one key is never shown for another.
 */
export function useAsync<T>(key: string, load: () => Promise<T>) {
  const [state, setState] = useState<State<T>>({ key, data: null, error: null })
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let current = true
    load().then(
      (data) => current && setState({ key, data, error: null }),
      (error: Error) =>
        current &&
        setState((old) => ({
          key,
          data: old.key === key ? old.data : null,
          error: error.message,
        })),
    )
    return () => {
      current = false
    }
    // `load` is recreated on every render; `key` describes when it actually changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, version])

  const reload = useCallback(() => setVersion((value) => value + 1), [])
  const fresh = state.key === key
  const data = fresh ? state.data : null
  const error = fresh ? state.error : null
  return { data, error, loading: !data && !error, reload }
}

/** Calls `tick` repeatedly while `active` is true. */
export function useInterval(tick: () => void, milliseconds: number, active: boolean) {
  useEffect(() => {
    if (!active) return
    const timer = window.setInterval(tick, milliseconds)
    return () => window.clearInterval(timer)
  }, [tick, milliseconds, active])
}
