// Customize modal — lets the customer exclude ingredients before ordering.
// The exclusions are turned into an order note like "No onions, No garlic",
// which the kitchen sees on the ticket.

import { useState } from 'react'

export interface CustomizeItem {
  id: number
  name: string
  ingredients?: string
}

interface Props {
  item: CustomizeItem | null
  onClose: () => void
  onConfirm: (note: string) => void
}

export default function CustomizeModal({ item, onClose, onConfirm }: Props) {
  const [excluded, setExcluded] = useState<string[]>([])

  if (!item) return null

  const ingredients = (item.ingredients || '')
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean)

  function toggle(ing: string) {
    setExcluded((cur) =>
      cur.includes(ing) ? cur.filter((i) => i !== ing) : [...cur, ing],
    )
  }

  function confirm() {
    const note = excluded.length ? excluded.map((i) => `No ${i}`).join(', ') : ''
    setExcluded([])
    onConfirm(note)
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <button className="modal-close" onClick={onClose} aria-label="Close">
          ×
        </button>
        <h2 className="pay-title">{item.name}</h2>

        {ingredients.length > 0 ? (
          <>
            <p className="muted">Tick anything you'd like to leave out:</p>
            <div className="excl-list">
              {ingredients.map((ing) => (
                <label
                  key={ing}
                  className={excluded.includes(ing) ? 'excl active' : 'excl'}
                >
                  <input
                    type="checkbox"
                    checked={excluded.includes(ing)}
                    onChange={() => toggle(ing)}
                  />
                  {ing}
                </label>
              ))}
            </div>
          </>
        ) : (
          <p className="muted">This item has no customizable ingredients.</p>
        )}

        <button className="pay-btn" onClick={confirm}>
          Add to cart
        </button>
      </div>
    </div>
  )
}
