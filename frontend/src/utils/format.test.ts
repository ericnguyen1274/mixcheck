import { describe, expect, it } from 'vitest'
import { toApiError } from '../services/api'
import { formatBytes, formatDelta, formatDuration, formatNumber, MISSING } from './format'
import { colorFor, FLOOR_DB } from './spectrogram'

describe('formatting', () => {
  it('formats durations and sizes', () => {
    expect(formatDuration(192.4)).toBe('3:12')
    expect(formatDuration(59.6)).toBe('1:00')
    expect(formatBytes(2 * 1024 ** 3)).toBe('2 GB')
    expect(formatBytes(1536 * 1024)).toBe('1.5 MB')
  })

  it('never shows a missing measurement as zero', () => {
    expect(formatNumber(null)).toBe(MISSING)
    expect(formatDelta(null)).toBe(MISSING)
    expect(formatNumber(0)).toBe('0.0')
  })

  it('signs differences', () => {
    expect(formatDelta(1.44)).toBe('+1.4')
    expect(formatDelta(-2, 0)).toBe('−2')
    expect(formatDelta(-0.01)).toBe('0.0')
  })

  it('clamps spectrogram colours', () => {
    expect(colorFor(FLOOR_DB - 50)).toEqual(colorFor(FLOOR_DB))
    expect(colorFor(10)).toEqual([255, 215, 140])
  })

  it('reads the API error envelope', () => {
    const error = toApiError(422, {
      error: {
        code: 'validation_error',
        message: 'Request validation failed.',
        details: [{ location: ['body', 'email'], message: 'Value error, Enter a valid email' }],
      },
    })
    expect(error.message).toBe('email: Enter a valid email')
    expect(toApiError(0, null).code).toBe('network_error')
  })
})
