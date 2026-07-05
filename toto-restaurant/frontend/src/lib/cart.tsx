// Shopping cart, shared across pages via React context.
//
// Each line is one dish + quantity + the customer's exclusion note ("No
// garlic"). The same dish with a DIFFERENT note is a separate line, so one
// pizza with and one without garlic coexist. The cart persists in
// localStorage so a refresh doesn't empty it; checkout turns all lines into
// a single order (the backend accepts nested items).

import {
  createContext, useContext, useEffect, useMemo, useState, ReactNode,
} from 'react'

export interface CartLine {
  itemId: number
  name: string
  price: string // decimal string as the API sends it, e.g. "9.50"
  qty: number
  note: string
}

interface CartValue {
  lines: CartLine[]
  count: number
  subtotal: number
  add: (line: Omit<CartLine, 'qty'>) => void
  setQty: (index: number, qty: number) => void
  remove: (index: number) => void
  clear: () => void
}

const CartContext = createContext<CartValue | null>(null)
const STORAGE_KEY = 'toto_cart'

function load(): CartLine[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    return raw ? (JSON.parse(raw) as CartLine[]) : []
  } catch {
    return [] // corrupted storage — start fresh rather than crash
  }
}

export function CartProvider({ children }: { children: ReactNode }) {
  const [lines, setLines] = useState<CartLine[]>(load)

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(lines))
  }, [lines])

  function add(line: Omit<CartLine, 'qty'>) {
    setLines((cur) => {
      // Same dish with the same note just bumps the quantity.
      const i = cur.findIndex(
        (l) => l.itemId === line.itemId && l.note === line.note,
      )
      if (i >= 0) {
        const next = [...cur]
        next[i] = { ...next[i], qty: next[i].qty + 1 }
        return next
      }
      return [...cur, { ...line, qty: 1 }]
    })
  }

  function setQty(index: number, qty: number) {
    setLines((cur) =>
      qty <= 0
        ? cur.filter((_, i) => i !== index)
        : cur.map((l, i) => (i === index ? { ...l, qty } : l)),
    )
  }

  function remove(index: number) {
    setLines((cur) => cur.filter((_, i) => i !== index))
  }

  function clear() {
    setLines([])
  }

  const count = lines.reduce((n, l) => n + l.qty, 0)
  const subtotal = lines.reduce((s, l) => s + parseFloat(l.price) * l.qty, 0)

  const value = useMemo(
    () => ({ lines, count, subtotal, add, setQty, remove, clear }),
    [lines, count, subtotal],
  )

  return <CartContext.Provider value={value}>{children}</CartContext.Provider>
}

export function useCart(): CartValue {
  const ctx = useContext(CartContext)
  if (!ctx) throw new Error('useCart must be used inside <CartProvider>')
  return ctx
}
