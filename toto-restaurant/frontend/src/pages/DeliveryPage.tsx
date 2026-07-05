// Delivery dashboard — visible to managers and drivers.
// Lists orders that are out for delivery, with the assigned driver and the ETA
// computed by the C++ service, and lets the driver mark them delivered.

import { useEffect, useState } from 'react'
import { apiFetch } from '../lib/api'

interface DeliveryInfo {
  driver_name: string | null
  eta_minutes: number | null
  is_delivered: boolean
}
interface Order {
  id: number
  customer_name: string
  address: string
  status: string
  total: string
  delivery_info: DeliveryInfo | null
}

export default function DeliveryPage() {
  const [orders, setOrders] = useState<Order[]>([])
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  async function load() {
    try {
      setOrders(await apiFetch<Order[]>('/api/orders/?status=OUT_FOR_DELIVERY'))
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  async function markDelivered(id: number) {
    setError(null)
    try {
      await apiFetch(`/api/orders/${id}/delivered/`, { method: 'POST' })
      await load()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <section className="card">
      <h2>Deliveries</h2>
      {error && <p className="error">{error}</p>}
      {loading ? (
        <p>Loading…</p>
      ) : orders.length === 0 ? (
        <p className="muted">No deliveries out right now.</p>
      ) : (
        <div className="ticket-grid">
          {orders.map((o) => (
            <div className="ticket" key={o.id}>
              <div className="ticket-head">
                <strong>Order #{o.id}</strong>
                <span className="badge status-OUT_FOR_DELIVERY">on the way</span>
              </div>
              <div className="muted">{o.customer_name}</div>
              <div className="muted">{o.address || 'No address'}</div>
              <div className="ticket-meta">
                <span>
                  Driver: <strong>{o.delivery_info?.driver_name ?? 'unassigned'}</strong>
                </span>
                <span>
                  ETA:{' '}
                  <strong>
                    {o.delivery_info?.eta_minutes != null
                      ? `${o.delivery_info.eta_minutes} min`
                      : '—'}
                  </strong>
                </span>
              </div>
              <div className="ticket-actions">
                <button onClick={() => markDelivered(o.id)}>Mark delivered</button>
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  )
}
