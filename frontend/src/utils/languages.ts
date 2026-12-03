/** Must match LANGUAGES in backend/app/lyrics/types.py. */
export const LANGUAGES: [string, string][] = [
  ['vi', 'Tiếng Việt'],
  ['en', 'English'],
  ['es', 'Español'],
  ['fr', 'Français'],
  ['de', 'Deutsch'],
  ['it', 'Italiano'],
  ['pt', 'Português'],
  ['nl', 'Nederlands'],
  ['sv', 'Svenska'],
  ['no', 'Norsk'],
  ['da', 'Dansk'],
  ['fi', 'Suomi'],
  ['pl', 'Polski'],
  ['cs', 'Čeština'],
  ['hu', 'Magyar'],
  ['ro', 'Română'],
  ['el', 'Ελληνικά'],
  ['ru', 'Русский'],
  ['uk', 'Українська'],
  ['tr', 'Türkçe'],
  ['ar', 'العربية'],
  ['he', 'עברית'],
  ['fa', 'فارسی'],
  ['hi', 'हिन्दी'],
  ['bn', 'বাংলা'],
  ['ta', 'தமிழ்'],
  ['ur', 'اردو'],
  ['ja', '日本語'],
  ['ko', '한국어'],
  ['zh', '简体中文'],
  ['zh-TW', '繁體中文'],
  ['th', 'ไทย'],
  ['lo', 'ລາວ'],
  ['km', 'ខ្មែរ'],
  ['my', 'မြန်မာ'],
  ['id', 'Bahasa Indonesia'],
  ['ms', 'Bahasa Melayu'],
  ['tl', 'Filipino'],
  ['sw', 'Kiswahili'],
]

const KEY = 'mixcheck.lyrics-language'

/** The last chosen language; an empty string means lyrics are switched off. */
export function savedLanguage(fallback = 'vi'): string {
  try {
    const value = localStorage.getItem(KEY)
    if (value === '' || LANGUAGES.some(([code]) => code === value)) return value ?? fallback
  } catch {
    /* storage blocked */
  }
  return fallback
}

export function saveLanguage(code: string) {
  try {
    localStorage.setItem(KEY, code)
  } catch {
    /* storage blocked */
  }
}
