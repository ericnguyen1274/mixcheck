import { LANGUAGES } from './languages'

export const NOTICES: Record<string, string> = {
  no_lyrics: 'No lyrics were detected. If the track has vocals, type or paste the words below.',
  translation_not_configured:
    'Translation is off. Add a free GEMINI_API_KEY to the .env file and restart to turn it on.',
  translation_auth_failed: 'The Gemini API key was rejected. Check it in the .env file.',
  translation_quota:
    'The free quota of the translation service is used up for now. Try again later, or tomorrow.',
  translation_blocked:
    'The translation service refused these lyrics. The dictionary meanings are still shown.',
  translation_unavailable:
    'The translation service could not be reached or refused the request. Try again later.',
  translation_incomplete: 'The translation did not finish. Try again, or shorten the lyrics.',
}

export const GENIUS_PROBLEMS: Record<string, string> = {
  genius_not_configured:
    'Add GENIUS_ACCESS_TOKEN to the .env file and restart to search for songs. You can still paste lyrics.',
}

export const YOUTUBE_PROBLEMS: Record<string, string> = {
  youtube_not_configured: 'Add YOUTUBE_API_KEY to the .env file and restart to read video details.',
}

export function languageName(code: string): string {
  return LANGUAGES.find(([value]) => value === code)?.[1] ?? code
}
