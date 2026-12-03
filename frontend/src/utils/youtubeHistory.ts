export interface Searched {
  url: string
  title: string
  channel: string
}

const KEY = 'mixcheck.youtube-history'
const MAX = 100

/** Links the user looked up before. Storage can be blocked, so every access is guarded. */
export function loadHistory(): Searched[] {
  try {
    const data: unknown = JSON.parse(localStorage.getItem(KEY) ?? '[]')
    if (!Array.isArray(data)) return []
    return data
      .filter(
        (x): x is Searched =>
          !!x &&
          typeof x.url === 'string' &&
          typeof x.title === 'string' &&
          typeof x.channel === 'string',
      )
      .slice(0, MAX)
  } catch {
    return []
  }
}

export function rememberVideo(item: Searched): Searched[] {
  const next = [item, ...loadHistory().filter((x) => x.url !== item.url)].slice(0, MAX)
  try {
    localStorage.setItem(KEY, JSON.stringify(next))
  } catch {
    /* not remembered */
  }
  return next
}
