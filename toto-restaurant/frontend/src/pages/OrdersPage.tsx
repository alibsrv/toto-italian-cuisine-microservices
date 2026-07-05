// My Orders — order history with live tracking. Polls the customer's own
// orders every few seconds so the status updates in near-real-time as the
// kitchen and driver progress it. Past orders can be re-ordered in one click:
// the same dishes (with their exclusion notes) go back into the cart at the
// CURRENT menu prices.

import { useEffect, useRef, useState } from 'react'
import { apiFetch } from '../lib/api'
import { useCart } from '../lib/cart'

interface DeliveryInfo {
  driver_name: string | null
  eta_minutes: number | null
}
interface PaymentInfo {
  status: string
  method: string
}
interface Item {
  menu_item: number | null
  name_snapshot: string
  qty: number
  note: string
}
interface Order {
  id: number
  status: string
  total: string
  created_at: string
  items: Item[]
  delivery_info: DeliveryInfo | null
  payment_info: PaymentInfo | null
}

interface MenuItemNow {
  id: number
  name: string
  price: string
  is_available: boolean
  stock: number
}

const STEPS = ['PLACED', 'CONFIRMED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY', 'DELIVERED']
const LABELS: Record<string, string> = {
  PLACED: 'Placed',
  CONFIRMED: 'Accepted',
  PREPARING: 'Cooking',
  READY: 'Ready',
  OUT_FOR_DELIVERY: 'On the way',
  DELIVERED: 'Delivered',
}

export default function OrdersPage() {
  const cart = useCart()
  const [orders, setOrders] = useState<Order[]>([])
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const timer = useRef<number | null>(null)

  // Re-ordering uses the CURRENT menu (prices change, dishes get retired),
  // so we look each historical line up by its menu_item id.
  async function reorder(order: Order) {
    setError(null)
    try {
      const menu = await apiFetch<MenuItemNow[]>('/api/menu-items/')
      const byId = new Map(menu.map((m) => [m.id, m]))
      let added = 0
      let skipped = 0
      for (const it of order.items) {
        const now = it.menu_item !== null ? byId.get(it.menu_item) : undefined
        if (!now || !now.is_available || now.stock <= 0) {
          skipped += 1
          continue
        }
        for (let i = 0; i < it.qty; i += 1) {
          cart.add({ itemId: now.id, name: now.name, price: now.price, note: it.note })
          added += 1
        }
      }
      setNotice(
        skipped === 0
          ? `${added} item${added === 1 ? '' : 's'} added to your cart.`
          : `${added} added to your cart — ${skipped} no longer available.`,
      )
      window.setTimeout(() => setNotice(null), 3500)
    } catch (e) {
      setError((e as Error).message)
    }
  }

  async function load() {
    try {
      setOrders(await apiFetch<Order[]>('/api/orders/?mine=1'))
      setError(null)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    // Poll every 4 seconds for live updates.
    timer.current = window.setInterval(load, 4000)
    return () => {
      if (timer.current) window.clearInterval(timer.current)
    }
  }, [])

  return (
    <section className="card">
      <h2>My orders <span className="live-dot" title="Live" /></h2>
      {notice && <p className="notice">{notice}</p>}
      {error && <p className="error">{error}</p>}
      {loading ? (
        <p>Loading…</p>
      ) : orders.length === 0 ? (
        <p className="muted">You haven't placed any orders yet.</p>
      ) : (
        <div className="order-list">
          {orders.map((o) => {
            const idx = STEPS.indexOf(o.status)
            return (
              <div className="order-card" key={o.id}>
                <div className="ticket-head">
                  <strong>Order #{o.id}</strong>
                  <span className="muted">
                    {new Date(o.created_at).toLocaleString([], {
                      dateStyle: 'medium',
                      timeStyle: 'short',
                    })}
                  </span>
                  <span>€{o.total}</span>
                </div>
                <ul className="ticket-items">
                  {o.items.map((it, i) => (
                    <li key={i}>
                      {it.qty} × {it.name_snapshot}
                      {it.note && <span className="muted"> — {it.note}</span>}
                    </li>
                  ))}
                </ul>

                {o.status === 'CANCELLED' ? (
                  <span className="badge out">Cancelled</span>
                ) : (
                  <div className="track">
                    {STEPS.map((s, i) => (
                      <div key={s} className={`track-step ${i <= idx ? 'done' : ''}`}>
                        <span className="track-dot" />
                        <span className="track-label">{LABELS[s]}</span>
                      </div>
                    ))}
                  </div>
                )}

                <div className="ticket-meta">
                  {o.delivery_info?.eta_minutes != null &&
                    o.status === 'OUT_FOR_DELIVERY' && (
                      <span>
                        Driver {o.delivery_info.driver_name ?? '—'} · ETA{' '}
                        {o.delivery_info.eta_minutes} min
                      </span>
                    )}
                  {o.payment_info && (
                    <span>
                      Payment: {o.payment_info.method} · {o.payment_info.status}
                    </span>
                  )}
                </div>

                {['DELIVERED', 'CANCELLED'].includes(o.status) && (
                  <div className="ticket-actions">
                    <button onClick={() => reorder(o)}>↺ Reorder</button>
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}
    </section>
  )
}
