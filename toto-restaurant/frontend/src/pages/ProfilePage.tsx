// Profile page — reachable from the "My profile" link in the header.
//
// Lets a logged-in customer edit their name / phone / delivery address, and
// permanently delete their account. On delete, the backend anonymises their
// past orders (keeps the financial records for the accountant) and removes the
// personal data — matching the Profile Management scenario.

import { useState } from 'react'
import { apiFetch } from '../lib/api'
import { useAuth } from '../lib/auth'

export default function ProfilePage({ onDone }: { onDone: () => void }) {
  const { user, updateProfile, deleteAccount } = useAuth()
  const [name, setName] = useState(user?.name ?? '')
  const [phone, setPhone] = useState(user?.phone ?? '')
  const [address, setAddress] = useState(user?.address ?? '')
  const [msg, setMsg] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [busy, setBusy] = useState(false)

  // Change-password form state (kept separate from the profile fields).
  const [curPw, setCurPw] = useState('')
  const [newPw, setNewPw] = useState('')
  const [newPw2, setNewPw2] = useState('')
  const [pwMsg, setPwMsg] = useState<string | null>(null)
  const [pwError, setPwError] = useState<string | null>(null)

  if (!user) {
    return (
      <section className="card">
        <p>Please log in to view your profile.</p>
      </section>
    )
  }

  async function save() {
    setError(null)
    setMsg(null)
    setBusy(true)
    try {
      await updateProfile({ name, phone, address })
      setMsg('Profile updated.')
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function changePassword() {
    setPwError(null)
    setPwMsg(null)
    setBusy(true)
    try {
      await apiFetch('/api/auth/change-password/', {
        method: 'POST',
        body: JSON.stringify({
          current_password: curPw,
          new_password: newPw,
          new_password2: newPw2,
        }),
      })
      setPwMsg('Password changed — use it next time you log in.')
      setCurPw('')
      setNewPw('')
      setNewPw2('')
    } catch (e) {
      setPwError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function remove() {
    setError(null)
    setBusy(true)
    try {
      await deleteAccount()
      onDone() // back to the menu; the user is now logged out
    } catch (e) {
      setError((e as Error).message)
      setBusy(false)
    }
  }

  return (
    <section className="card">
      <h2>My profile</h2>

      {msg && <p className="notice">{msg}</p>}
      {error && <p className="error">{error}</p>}

      <div className="profile-form">
        <label>
          Name
          <input value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <label>
          Email (used to log in)
          <input value={user.email} disabled />
        </label>
        <label>
          Phone
          <input value={phone} onChange={(e) => setPhone(e.target.value)} />
        </label>
        <label>
          Delivery address
          <input value={address} onChange={(e) => setAddress(e.target.value)} />
        </label>
        <button onClick={save} disabled={busy}>
          {busy ? 'Saving…' : 'Save changes'}
        </button>
      </div>

      <div className="pw-zone">
        <h3>Change password</h3>
        {pwMsg && <p className="notice">{pwMsg}</p>}
        {pwError && <p className="error">{pwError}</p>}
        <div className="profile-form">
          <label>
            Current password
            <input
              type="password"
              value={curPw}
              onChange={(e) => setCurPw(e.target.value)}
            />
          </label>
          <label>
            New password
            <input
              type="password"
              value={newPw}
              onChange={(e) => setNewPw(e.target.value)}
            />
          </label>
          <label>
            Repeat new password
            <input
              type="password"
              value={newPw2}
              onChange={(e) => setNewPw2(e.target.value)}
            />
          </label>
          <button
            onClick={changePassword}
            disabled={busy || !curPw || !newPw || !newPw2}
          >
            {busy ? 'Working…' : 'Change password'}
          </button>
        </div>
      </div>

      <div className="danger-zone">
        <h3>Delete account</h3>
        <p className="muted">
          This permanently deletes your account. Your past orders are kept but
          anonymised, so the restaurant's records stay accurate.
        </p>
        {!confirmDelete ? (
          <button className="danger" onClick={() => setConfirmDelete(true)}>
            Delete my account
          </button>
        ) : (
          <div className="confirm-row">
            <span>Are you sure? This can't be undone.</span>
            <button className="danger" onClick={remove} disabled={busy}>
              Yes, delete
            </button>
            <button className="link" onClick={() => setConfirmDelete(false)}>
              Cancel
            </button>
          </div>
        )}
      </div>
    </section>
  )
}
