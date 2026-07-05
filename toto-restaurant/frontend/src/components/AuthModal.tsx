// Register / Log in / Reset-password modal.
//
// Sign up: name, email, password (twice), phone, address.
// Log in: email + password, with a "Forgot password?" link.
// Reset: prove ownership with email + the phone on file, then set a new
// password (no email needed — the no-email reset flow).

import { useState } from 'react'
import { useAuth } from '../lib/auth'

interface Props {
  open: boolean
  onClose: () => void
  message?: string
}

type Mode = 'register' | 'login' | 'reset'

export default function AuthModal({ open, onClose, message }: Props) {
  const { register, login, resetPassword } = useAuth()
  const [mode, setMode] = useState<Mode>('register')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [password2, setPassword2] = useState('')
  const [phone, setPhone] = useState('')
  const [address, setAddress] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  if (!open) return null

  async function submit() {
    setError(null)
    if ((mode === 'register' || mode === 'reset') && password !== password2) {
      setError('The two passwords do not match.')
      return
    }
    setBusy(true)
    try {
      if (mode === 'register') {
        await register({ name, email, password, password2, phone, address })
      } else if (mode === 'login') {
        await login(email, password)
      } else {
        await resetPassword({
          email,
          phone,
          new_password: password,
          new_password2: password2,
        })
      }
      onClose()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  function switchMode(next: Mode) {
    setMode(next)
    setError(null)
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <button className="modal-close" onClick={onClose} aria-label="Close">
          ×
        </button>

        <div className="tabs">
          <button
            className={mode === 'register' ? 'tab active' : 'tab'}
            onClick={() => switchMode('register')}
          >
            Sign up
          </button>
          <button
            className={mode === 'login' || mode === 'reset' ? 'tab active' : 'tab'}
            onClick={() => switchMode('login')}
          >
            Log in
          </button>
        </div>

        {mode === 'reset' && <p className="modal-msg">Reset your password using the email and phone number on your account.</p>}
        {message && mode !== 'reset' && <p className="modal-msg">{message}</p>}
        {error && <p className="error">{error}</p>}

        <div className="modal-form">
          {mode === 'register' && (
            <input placeholder="Full name" value={name} onChange={(e) => setName(e.target.value)} />
          )}

          <input
            placeholder="Email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />

          {mode === 'reset' && (
            <input placeholder="Phone number on your account" value={phone} onChange={(e) => setPhone(e.target.value)} />
          )}

          <input
            placeholder={mode === 'reset' ? 'New password (min 8 characters)' : 'Password (min 8 characters)'}
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />

          {(mode === 'register' || mode === 'reset') && (
            <input
              placeholder="Confirm password"
              type="password"
              value={password2}
              onChange={(e) => setPassword2(e.target.value)}
            />
          )}

          {mode === 'register' && (
            <>
              <input placeholder="Phone (optional)" value={phone} onChange={(e) => setPhone(e.target.value)} />
              <input placeholder="Delivery address (optional)" value={address} onChange={(e) => setAddress(e.target.value)} />
            </>
          )}

          <button onClick={submit} disabled={busy}>
            {busy
              ? 'Please wait…'
              : mode === 'register'
              ? 'Create account'
              : mode === 'login'
              ? 'Log in'
              : 'Reset password'}
          </button>
        </div>

        {mode === 'login' && (
          <button className="link modal-link" onClick={() => switchMode('reset')}>
            Forgot password?
          </button>
        )}
        {mode === 'reset' && (
          <button className="link modal-link" onClick={() => switchMode('login')}>
            ← Back to log in
          </button>
        )}
      </div>
    </div>
  )
}
