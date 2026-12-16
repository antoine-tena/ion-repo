import { describe, expect, it } from 'vitest'

import { BACKEND_CONNECTING, BACKEND_DOWN, BACKEND_UP } from '../../app/utils/constants'

describe('the texts of the backend status', () => {
  it('each tells something, and no two are the same', () => {
    const texts = [BACKEND_CONNECTING, BACKEND_DOWN, BACKEND_UP]

    expect(texts.every(text => text.trim().length > 0)).toBe(true)
    expect(new Set(texts).size).toBe(texts.length)
  })
})
