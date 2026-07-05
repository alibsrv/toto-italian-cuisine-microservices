// Edit-dish modal (manager only). Every field of a menu item is editable:
// name, category, price, description, the comma-separated ingredients list
// (which is what customers can exclude from), stock, and availability.
// Saves with a PATCH to /api/menu-items/<id>/ and surfaces the backend's
// per-field validation errors.

import { useEffect, useState } from 'react'
import { apiFetch } from '../lib/api'

export interface EditableDish {
  id: number
  name: string
  description: string
  price: string
  ingredients: string
  stock: number
  is_available: boolean
  category: number | null
}

export interface CategoryOption {
  id: number
  name: string
}

interface Props {
  item: EditableDish | null
  categories: CategoryOption[]
  onClose: () => void
  onSaved: () => void
}

export default function EditDishModal({ item, categories, onClose, onSaved }: Props) {
  const [form, setForm] = useState<EditableDish | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  // Copy the dish into local form state whenever a new one is opened.
  useEffect(() => {
    setForm(item ? { ...item } : null)
    setError(null)
  }, [item])

  if (!item || !form) return null

  function set<K extends keyof EditableDish>(key: K, value: EditableDish[K]) {
    setForm((cur) => (cur ? { ...cur, [key]: value } : cur))
  }

  async function save() {
    if (!form) return
    setError(null)
    setBusy(true)
    try {
      await apiFetch(`/api/menu-items/${form.id}/`, {
        method: 'PATCH',
        body: JSON.stringify({
          name: form.name,
          description: form.description,
          price: form.price,
          ingredients: form.ingredients,
          stock: form.stock,
          is_available: form.is_available,
          category: form.category,
        }),
      })
      onSaved()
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
        <h2 className="pay-title">Edit dish</h2>

        {error && <p className="error">{error}</p>}

        <div className="modal-form">
          <label className="field-label">
            Name
            <input value={form.name} onChange={(e) => set('name', e.target.value)} />
          </label>
          <label className="field-label">
            Category
            <select
              value={form.category ?? ''}
              onChange={(e) =>
                set('category', e.target.value === '' ? null : Number(e.target.value))
              }
            >
              <option value="">— none —</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </label>
          <label className="field-label">
            Price (€)
            <input value={form.price} onChange={(e) => set('price', e.target.value)} />
          </label>
          <label className="field-label">
            Description
            <input
              value={form.description}
              onChange={(e) => set('description', e.target.value)}
            />
          </label>
          <label className="field-label">
            Ingredients (comma-separated — customers can exclude these)
            <input
              value={form.ingredients}
              placeholder="e.g. Spicy salami, Tomato, Mozzarella"
              onChange={(e) => set('ingredients', e.target.value)}
            />
          </label>
          <label className="field-label">
            Portions in stock
            <input
              type="number"
              min={0}
              value={form.stock}
              onChange={(e) => set('stock', Math.max(0, Number(e.target.value)))}
            />
          </label>
          <label className="check-label">
            <input
              type="checkbox"
              checked={form.is_available}
              onChange={(e) => set('is_available', e.target.checked)}
            />
            Available for ordering
          </label>
        </div>

        <button className="pay-btn" onClick={save} disabled={busy}>
          {busy ? 'Saving…' : 'Save changes'}
        </button>
      </div>
    </div>
  )
}
