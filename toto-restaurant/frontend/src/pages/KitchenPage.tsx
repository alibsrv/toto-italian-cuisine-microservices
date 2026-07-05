// Kitchen dashboard — visible to managers and chefs.
// Shows the live queue (placed / confirmed / preparing) and lets the kitchen
// advance each order: Accept -> Start preparing -> Mark ready. Marking ready
// asks the C++ service to plan the delivery route and moves it to Deliveries.

import { useEffect, useState } from 'react'
import { apiFetch } from '../lib/api'

interface Item {
  name_snapshot: string
  qty: number
  note: string
}
interface Order {
  id: number
  customer_name: string
  status: string
  prep_minutes: number
  items: Item[]
}

export default function KitchenPage() {
  const [orders, setOrders] = useState<Order[]>([])
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  async function load() {
    try {
      const data = await apiFetch<Order[]>(
        '/api/orders/?status=PLACED,CONFIRMED,PREPARING',
      )
      setOrders(data)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  async function act(id: number, action: string) {
    setError(null)
    try {
      await apiFetch(`/api/orders/${id}/${action}/`, { method: 'POST' })
      await load()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <section className="card">
      <h2>Kitchen queue</h2>
      {error && <p className="error">{error}</p>}
      {loading ? (
        <p>Loading…</p>
      ) : orders.length === 0 ? (
        <p className="muted">No orders waiting. 🎉</p>
      ) : (
        <div className="ticket-grid">
          {orders.map((o) => (
            <div className="ticket" key={o.id}>
              <div className="ticket-head">
                <strong>Order #{o.id}</strong>
                <span className={`badge status-${o.status}`}>{o.status}</span>
              </div>
              <div className="muted">{o.customer_name}</div>
              <ul className="ticket-items">
                {o.items.map((it, i) => (
                  <li key={i}>
                    {it.qty} × {it.name_snapshot}
                    {it.note && <span className="excl-note"> — {it.note}</span>}
                  </li>
                ))}
              </ul>
              <div className="ticket-actions">
                {o.status === 'PLACED' && (
                  <button onClick={() => act(o.id, 'accept')}>Accept</button>
                )}
                {o.status === 'CONFIRMED' && (
                  <button onClick={() => act(o.id, 'prepare')}>Start preparing</button>
                )}
                {o.status === 'PREPARING' && (
                  <button onClick={() => act(o.id, 'ready')}>Mark ready</button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  )
}
