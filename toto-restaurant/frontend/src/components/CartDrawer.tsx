// The cart: a floating button that opens a slide-in drawer.
//
// Checkout posts ONE order containing every cart line (the backend accepts
// nested items and computes totals server-side), then hands over to the
// existing PaymentModal. The cart only empties after a successful payment
// step, so a failed card never loses the customer's selection.

import { useState } from 'react'
import { apiFetch } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useCart } from '../lib/cart'
import PaymentModal, { PayOrder } from './PaymentModal'

const DELIVERY_FEE = 2.5

export default function CartDrawer({
  onRequireAuth,
  onNotice,
}: {
  onRequireAuth: (message?: string) => void
  onNotice: (message: string) => void
}) {
  const { user, refresh } = useAuth()
  const cart = useCart()
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [payOrder, setPayOrder] = useState<PayOrder | null>(null)

  async function checkout() {
    if (!user) {
      setOpen(false)
      onRequireAuth('Please log in to place your order.')
      return
    }
    setError(null)
    setBusy(true)
    try {
      const created = await apiFetch<{ id: number; total: string }>('/api/orders/', {
        method: 'POST',
        body: JSON.stringify({
          customer_name: user.name || user.email,
          address: user.address || '',
          delivery_fee: DELIVERY_FEE.toFixed(2),
          items: cart.lines.map((l) => ({
            menu_item: l.itemId,
            qty: l.qty,
            note: l.note,
          })),
        }),
      })
      setPayOrder({ id: created.id, total: created.total })
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const total = cart.subtotal + (cart.lines.length ? DELIVERY_FEE : 0)

  return (
    <>
      {/* Floating cart button — hidden while empty to keep the UI clean. */}
      {cart.count > 0 && (
        <button className="cart-fab" onClick={() => setOpen(true)}>
          🛒 Cart
          <span className="cart-fab-count">{cart.count}</span>
        </button>
      )}

      {open && (
        <div className="drawer-overlay" onClick={() => setOpen(false)}>
          <aside className="drawer" onClick={(e) => e.stopPropagation()}>
            <div className="drawer-head">
              <h2>Your cart</h2>
              <button className="modal-close" onClick={() => setOpen(false)} aria-label="Close">
                ×
              </button>
            </div>

            {error && <p className="error">{error}</p>}

            {cart.lines.length === 0 ? (
              <p className="muted">Your cart is empty.</p>
            ) : (
              <>
                <ul className="cart-lines">
                  {cart.lines.map((line, i) => (
                    <li key={`${line.itemId}-${line.note}`} className="cart-line">
                      <div className="cart-line-info">
                        <strong>{line.name}</strong>
                        {line.note && <div className="excl-note">{line.note}</div>}
                        <div className="muted">€{line.price} each</div>
                      </div>
                      <div className="qty-step">
                        <button onClick={() => cart.setQty(i, line.qty - 1)}>−</button>
                        <span>{line.qty}</span>
                        <button onClick={() => cart.setQty(i, line.qty + 1)}>+</button>
                      </div>
                      <div className="cart-line-price">
                        €{(parseFloat(line.price) * line.qty).toFixed(2)}
                      </div>
                      <button className="link" onClick={() => cart.remove(i)}>
                        ✕
                      </button>
                    </li>
                  ))}
                </ul>

                <div className="cart-summary">
                  <div>
                    <span>Subtotal</span>
                    <span>€{cart.subtotal.toFixed(2)}</span>
                  </div>
                  <div>
                    <span>Delivery</span>
                    <span>€{DELIVERY_FEE.toFixed(2)}</span>
                  </div>
                  <div className="cart-total">
                    <span>Total</span>
                    <span>€{total.toFixed(2)}</span>
                  </div>
                </div>

                <button className="pay-btn" onClick={checkout} disabled={busy}>
                  {busy ? 'Placing order…' : 'Checkout'}
                </button>
              </>
            )}
          </aside>
        </div>
      )}

      <PaymentModal
        order={payOrder}
        onClose={() => setPayOrder(null)}
        onPaid={(msg) => {
          setPayOrder(null)
          setOpen(false)
          cart.clear()
          onNotice(msg)
          refresh() // update the loyalty-points chip in the header
        }}
      />
    </>
  )
}
