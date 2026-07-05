// Dine-in reservations.
//
// The customer picks a date, party size and one of the restaurant's time
// slots (fetched from /api/reservations/availability/, so the frontend can
// never offer a slot the backend would reject). Booking creates a PENDING
// hold that keeps the table for 15 minutes — the countdown runs here — and
// the customer confirms (or cancels) within that window.

import { useCallback, useEffect, useState } from 'react'
import { apiFetch } from '../lib/api'
import { useAuth } from '../lib/auth'

interface Slot {
  time: string
  free: boolean
}

interface Reservation {
  id: number
  table_number: number
  seats: number
  guest_name: string
  party_size: number
  date: string
  time: string
  status: string
  seconds_left: number | null
}

function today(): string {
  return new Date().toISOString().slice(0, 10)
}

// "8:47" style mm:ss for the hold countdown.
function mmss(total: number): string {
  const m = Math.floor(total / 60)
  const s = total % 60
  return `${m}:${String(s).padStart(2, '0')}`
}

export default function ReservationsPage() {
  const { user } = useAuth()

  // booking form
  const [date, setDate] = useState(today())
  const [partySize, setPartySize] = useState(2)
  const [slots, setSlots] = useState<Slot[]>([])
  const [chosen, setChosen] = useState<string | null>(null)
  const [guestName, setGuestName] = useState(user?.name ?? '')
  const [phone, setPhone] = useState(user?.phone ?? '')

  // my reservations
  const [mine, setMine] = useState<Reservation[]>([])
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  // Tick once a second so every PENDING countdown stays live.
  const [, setTick] = useState(0)
  useEffect(() => {
    const id = window.setInterval(() => setTick((t) => t + 1), 1000)
    return () => window.clearInterval(id)
  }, [])
  // Wall-clock deadlines derived from seconds_left at fetch time.
  const [deadlines, setDeadlines] = useState<Record<number, number>>({})

  const loadMine = useCallback(async () => {
    try {
      const rows = await apiFetch<Reservation[]>('/api/reservations/')
      setMine(rows)
      const d: Record<number, number> = {}
      rows.forEach((r) => {
        if (r.seconds_left !== null) d[r.id] = Date.now() + r.seconds_left * 1000
      })
      setDeadlines(d)
    } catch (e) {
      setError((e as Error).message)
    }
  }, [])

  const loadSlots = useCallback(async () => {
    setChosen(null)
    try {
      const data = await apiFetch<{ slots: Slot[] }>(
        `/api/reservations/availability/?date=${date}&party_size=${partySize}`,
      )
      setSlots(data.slots)
    } catch (e) {
      setError((e as Error).message)
    }
  }, [date, partySize])

  useEffect(() => {
    loadMine()
  }, [loadMine])

  useEffect(() => {
    loadSlots()
  }, [loadSlots])

  function secondsLeft(r: Reservation): number | null {
    const deadline = deadlines[r.id]
    if (r.status !== 'PENDING' || deadline === undefined) return null
    return Math.max(0, Math.round((deadline - Date.now()) / 1000))
  }

  async function book() {
    if (!chosen) {
      setError('Pick a time slot first.')
      return
    }
    setError(null)
    setBusy(true)
    try {
      await apiFetch('/api/reservations/', {
        method: 'POST',
        body: JSON.stringify({
          date,
          time: chosen,
          party_size: partySize,
          guest_name: guestName,
          phone,
        }),
      })
      setNotice('Table held for 15 minutes — please confirm below.')
      window.setTimeout(() => setNotice(null), 4000)
      await Promise.all([loadMine(), loadSlots()])
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function action(id: number, verb: 'confirm' | 'cancel') {
    setError(null)
    try {
      await apiFetch(`/api/reservations/${id}/${verb}/`, { method: 'POST' })
      await Promise.all([loadMine(), loadSlots()])
    } catch (e) {
      setError((e as Error).message)
    }
  }

  if (!user) return null // the nav only shows this page when logged in

  const active = mine.filter((r) => ['PENDING', 'CONFIRMED', 'SEATED'].includes(r.status))
  const past = mine.filter((r) => !['PENDING', 'CONFIRMED', 'SEATED'].includes(r.status))

  return (
    <section className="card">
      <h2>Dine in — reserve a table</h2>
      <p className="muted">
        Pick a slot and we hold a table for 15 minutes while you confirm.
        Parties stay for up to 90 minutes.
      </p>

      {notice && <p className="notice">{notice}</p>}
      {error && <p className="error">{error}</p>}

      <div className="reserve-form">
        <label>
          Date
          <input
            type="date"
            value={date}
            min={today()}
            onChange={(e) => setDate(e.target.value)}
          />
        </label>
        <label>
          Guests
          <select
            value={partySize}
            onChange={(e) => setPartySize(Number(e.target.value))}
          >
            {[1, 2, 3, 4, 5, 6, 7, 8].map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
        </label>
        <label>
          Name
          <input value={guestName} onChange={(e) => setGuestName(e.target.value)} />
        </label>
        <label>
          Phone
          <input value={phone} onChange={(e) => setPhone(e.target.value)} />
        </label>
      </div>

      <div className="slot-row">
        {slots.map((s) => (
          <button
            key={s.time}
            className={chosen === s.time ? 'slot active' : 'slot'}
            disabled={!s.free}
            onClick={() => setChosen(s.time)}
          >
            {s.time}
          </button>
        ))}
      </div>

      <button className="pay-btn reserve-btn" onClick={book} disabled={busy || !chosen}>
        {busy ? 'Booking…' : chosen ? `Reserve for ${chosen}` : 'Pick a slot'}
      </button>

      {active.length > 0 && (
        <>
          <h3 className="res-list-title">Your reservations</h3>
          <div className="res-list">
            {active.map((r) => {
              const left = secondsLeft(r)
              return (
                <div key={r.id} className="res-card">
                  <div className="res-info">
                    <strong>
                      {r.date} at {r.time}
                    </strong>
                    <span className="muted">
                      Table {r.table_number} · {r.party_size} guests
                    </span>
                  </div>
                  <div className="res-side">
                    <span className={`badge status-${r.status}`}>{r.status}</span>
                    {r.status === 'PENDING' && left !== null && (
                      <span className={left < 120 ? 'hold-timer urgent' : 'hold-timer'}>
                        ⏳ {mmss(left)}
                      </span>
                    )}
                  </div>
                  <div className="res-actions">
                    {r.status === 'PENDING' && (
                      <button onClick={() => action(r.id, 'confirm')}>Confirm</button>
                    )}
                    {['PENDING', 'CONFIRMED'].includes(r.status) && (
                      <button className="link" onClick={() => action(r.id, 'cancel')}>
                        Cancel
                      </button>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        </>
      )}

      {past.length > 0 && (
        <>
          <h3 className="res-list-title muted">Past & cancelled</h3>
          <div className="res-list faded">
            {past.map((r) => (
              <div key={r.id} className="res-card">
                <div className="res-info">
                  <strong>
                    {r.date} at {r.time}
                  </strong>
                  <span className="muted">
                    Table {r.table_number} · {r.party_size} guests
                  </span>
                </div>
                <span className={`badge status-${r.status}`}>{r.status}</span>
              </div>
            ))}
          </div>
        </>
      )}
    </section>
  )
}
