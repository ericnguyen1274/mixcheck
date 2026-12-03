import { describe, expect, it } from 'vitest'
import { Trie } from './trie'

describe('Trie', () => {
  it('suggests words by prefix, ignoring case and accents', () => {
    const trie = new Trie()
    ;['Beyoncé - Halo', 'Beat It', 'Bohemian Rhapsody', 'Halo'].forEach((x) => trie.insert(x))
    expect(trie.suggest('be')).toEqual(['Beat It', 'Beyoncé - Halo'])
    expect(trie.suggest('BEYONCE')).toEqual(['Beyoncé - Halo'])
    expect(trie.suggest('x')).toEqual([])
    expect(trie.size).toBe(4)
  })

  it('ranks repeated words first and respects the limit', () => {
    const trie = new Trie()
    trie.insert('alpha')
    trie.insert('alps')
    trie.insert('alps')
    trie.insert('alto')
    expect(trie.suggest('al', 2)).toEqual(['alps', 'alpha'])
    expect(trie.suggest('al', 0)).toEqual([])
    expect(trie.size).toBe(3)
  })

  it('handles empty input and very long words', () => {
    const trie = new Trie()
    trie.insert('   ')
    expect(trie.size).toBe(0)
    const long = 'a'.repeat(50_000)
    trie.insert(long)
    expect(trie.suggest('aaa')).toEqual([long])
    expect(trie.has(long)).toBe(true)
    expect(trie.has('aa')).toBe(false)
  })
})
