/** Prefix tree for autocomplete. Looking up a prefix costs O(L) for a prefix of L characters. */

interface Node {
  children: Map<string, Node>
  /** The text as it was added, set when a word ends here. */
  value?: string
  weight: number
}

const node = (): Node => ({ children: new Map(), weight: 0 })

/** Case and accent-insensitive key, so "Beyoncé" is found by "beyonce". */
export function keyOf(text: string): string {
  return text.normalize('NFD').replace(/\p{M}/gu, '').normalize('NFC').toLocaleLowerCase().trim()
}

export class Trie {
  private root = node()
  private count = 0

  get size(): number {
    return this.count
  }

  /** Adding the same text again makes it rank higher. */
  insert(text: string, weight = 1): void {
    const key = keyOf(text)
    if (!key) return
    let current = this.root
    for (const char of key) {
      let next = current.children.get(char)
      if (!next) {
        next = node()
        current.children.set(char, next)
      }
      current = next
    }
    if (current.value === undefined) this.count++
    current.value = text.trim()
    current.weight += weight
  }

  has(text: string): boolean {
    return this.find(keyOf(text))?.value !== undefined
  }

  /** Words starting with `prefix`, heavier first, then alphabetical. */
  suggest(prefix: string, limit = 8): string[] {
    const start = this.find(keyOf(prefix))
    if (!start || limit < 1) return []
    const found: Node[] = []
    // An explicit stack: a long word must not overflow the call stack.
    const stack = [start]
    while (stack.length) {
      const current = stack.pop() as Node
      if (current.value !== undefined) found.push(current)
      for (const child of current.children.values()) stack.push(child)
    }
    return found
      .sort((a, b) => b.weight - a.weight || (a.value as string).localeCompare(b.value as string))
      .slice(0, limit)
      .map((item) => item.value as string)
  }

  private find(key: string): Node | undefined {
    let current: Node | undefined = this.root
    for (const char of key) {
      current = current.children.get(char)
      if (!current) return undefined
    }
    return current
  }
}
