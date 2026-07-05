// Payment modal. Opens after an order is placed. Cash on delivery is instant;
// card is simulated (a test card ending 0002 is declined). Customers can also
// redeem loyalty points for a discount (100 points = EUR 1).

import { useState } from 'react'
import { apiFetch } from '../lib/api'
import { useAuth } from '../lib/auth'

export interface PayOrder {
  id: number
  total: string
}

interface Props {
  order: PayOrder | null
  onClose: () => void
  onPaid: (message: string) => void
}

export default function PaymentModal({ order, onClose, onPaid }: Props) {
  const { user } = useAuth()
  const [method, setMethod] = useState<'COD' | 'CARD'>('COD')
  const [card, setCard] = useState('')
  const [redeem, setRedeem] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  if (!order) return null

  const points = user?.loyalty_points ?? 0
  const maxRedeemable = Math.min(
    Math.floor(points / 100) * 100,
    Math.floor(parseFloat(order.total)) * 100,
  )
  const discount = redeem / 100

  async function pay() {
    if (!order) return
    setError(null)
    setBusy(true)
    try {
      const body: Record<string, string | number> = { method }
      if (method === 'CARD') body.card_number = card
      if (redeem > 0) body.redeem_points = redeem
      const p = await apiFetch<{ status: string }>(`/api/orders/${order.id}/pay/`, {
        method: 'POST',
        body: JSON.stringify(body),
      })
      onPaid(
        p.status === 'PAID'
          ? 'Payment successful — your order is confirmed!'
          : 'Order placed — you can pay cash on delivery.',
      )
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <button className="modal-close" onClick={onClose} aria-label="Close">
          ×
        </button>
        <h2 className="pay-title">Checkout</h2>
        <p className="pay-total">
          Total: <strong>€{order.total}</strong>
          {discount > 0 && (
            <span className="pay-discount"> − €{discount.toFixed(2)} points</span>
          )}
        </p>

        {error && <p className="error">{error}</p>}

        <div className="pay-methods">
          <label className={method === 'COD' ? 'pay-opt active' : 'pay-opt'}>
            <input type="radio" checked={method === 'COD'} onChange={() => setMethod('COD')} />
            Cash on delivery
          </label>
          <label className={method === 'CARD' ? 'pay-opt active' : 'pay-opt'}>
            <input type="radio" checked={method === 'CARD'} onChange={() => setMethod('CARD')} />
            Card
          </label>
        </div>

        {method === 'CARD' && (
          <div className="modal-form">
            <input placeholder="Card number" value={card} onChange={(e) => setCard(e.target.value)} />
            <p className="muted pay-hint">
              Simulated — any number works. One ending in 0002 is declined.
            </p>
          </div>
        )}

        {maxRedeemable >= 100 && (
          <div className="redeem-box">
            <div className="redeem-head">
              <span>Use loyalty points ({points} available)</span>
              <span>−€{discount.toFixed(2)}</span>
            </div>
            <input
              type="range"
              min={0}
              max={maxRedeemable}
              step={100}
              value={redeem}
              onChange={(e) => setRedeem(Number(e.target.value))}
            />
            <div className="muted pay-hint">
              {redeem > 0 ? `Redeeming ${redeem} points` : '100 points = €1 off'}
            </div>
          </div>
        )}

        <button className="pay-btn" onClick={pay} disabled={busy}>
          {busy ? 'Processing…' : method === 'COD' ? 'Place order' : `Pay €${(parseFloat(order.total) - discount).toFixed(2)}`}
        </button>
      </div>
    </div>
  )
}
