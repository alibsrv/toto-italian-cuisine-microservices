// Rewards — the customer's loyalty balance, how points work, and the full
// points history (the "bonus list").

import { useEffect, useState } from 'react'
import { apiFetch } from '../lib/api'

interface Txn {
  points: number
  reason: string
  created_at: string
}

export default function LoyaltyPage() {
  const [points, setPoints] = useState<number>(0)
  const [history, setHistory] = useState<Txn[]>([])
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    apiFetch<{ points: number; history: Txn[] }>('/api/auth/loyalty/')
      .then((r) => {
        setPoints(r.points)
        setHistory(r.history)
      })
      .catch((e) => setError((e as Error).message))
      .finally(() => setLoading(false))
  }, [])

  return (
    <section className="card">
      <h2>Rewards</h2>
      {error && <p className="error">{error}</p>}

      <div className="points-hero">
        <div className="points-value">{points}</div>
        <div className="points-label">loyalty points</div>
      </div>

      <div className="rewards-how">
        <strong>How it works</strong>
        <ul>
          <li>Earn <strong>1 point for every €1</strong> you spend.</li>
          <li>Orders over <strong>€20</strong> earn a <strong>10-point bonus</strong>.</li>
          <li>Redeem <strong>100 points for €1 off</strong> at checkout.</li>
        </ul>
      </div>

      <h3 className="hist-title">Points history</h3>
      {loading ? (
        <p>Loading…</p>
      ) : history.length === 0 ? (
        <p className="muted">No points activity yet — place an order to start earning.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>When</th>
              <th>Reason</th>
              <th style={{ textAlign: 'right' }}>Points</th>
            </tr>
          </thead>
          <tbody>
            {history.map((t, i) => (
              <tr key={i}>
                <td className="muted">{new Date(t.created_at).toLocaleString()}</td>
                <td>{t.reason}</td>
                <td
                  style={{ textAlign: 'right', fontWeight: 600 }}
                  className={t.points < 0 ? 'pts-neg' : 'pts-pos'}
                >
                  {t.points > 0 ? `+${t.points}` : t.points}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}
