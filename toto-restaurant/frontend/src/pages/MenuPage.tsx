// The menu — a searchable, filterable card grid.
//
// Customers: search, filter by category, customise a dish (exclusions) and
// add it to the shared cart (see lib/cart.tsx; checkout lives in the drawer).
// Managers additionally get: add dish, edit price in place, delete.

import { useEffect, useMemo, useState } from 'react'
import { apiFetch } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useCart } from '../lib/cart'
import CustomizeModal, { CustomizeItem } from '../components/CustomizeModal'
import EditDishModal, { CategoryOption, EditableDish } from '../components/EditDishModal'

interface MenuItem {
  id: number
  name: string
  description: string
  price: string
  is_available: boolean
  category: number | null
  category_name?: string | null
  stock: number
  ingredients: string
}

// A friendly emoji per category keeps the cards visual without depending on
// hosted images (image_url stays supported in the model for future work).
const CATEGORY_EMOJI: Record<string, string> = {
  Pizza: '🍕',
  Pasta: '🍝',
  Drinks: '🥤',
}

export default function MenuPage({
  onRequireAuth,
}: {
  onRequireAuth: (message?: string) => void
}) {
  const { user } = useAuth()
  const cart = useCart()
  const canManage = user?.role === 'manager'

  const [items, setItems] = useState<MenuItem[]>([])
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState<string>('All')
  const [name, setName] = useState('')
  const [price, setPrice] = useState('')
  const [description, setDescription] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [customizeItem, setCustomizeItem] = useState<CustomizeItem | null>(null)
  const [editItem, setEditItem] = useState<EditableDish | null>(null)
  const [allCategories, setAllCategories] = useState<CategoryOption[]>([])

  async function load() {
    try {
      setItems(await apiFetch<MenuItem[]>('/api/menu-items/'))
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  // The manager's edit modal needs the category list for its dropdown.
  useEffect(() => {
    if (!canManage) return
    apiFetch<CategoryOption[]>('/api/categories/')
      .then(setAllCategories)
      .catch(() => setAllCategories([]))
  }, [canManage])

  const categories = useMemo(() => {
    const names = new Set<string>()
    items.forEach((i) => i.category_name && names.add(i.category_name))
    return ['All', ...Array.from(names)]
  }, [items])

  const visible = items.filter((item) => {
    if (category !== 'All' && item.category_name !== category) return false
    const q = search.trim().toLowerCase()
    if (!q) return true
    return (
      item.name.toLowerCase().includes(q) ||
      item.description.toLowerCase().includes(q) ||
      item.ingredients.toLowerCase().includes(q)
    )
  })

  function flash(message: string) {
    setNotice(message)
    window.setTimeout(() => setNotice(null), 2500)
  }

  // --- customer actions ----------------------------------------------------

  function startAdd(item: MenuItem) {
    if (!user) {
      onRequireAuth('Please create an account or log in to order.')
      return
    }
    setCustomizeItem({ id: item.id, name: item.name, ingredients: item.ingredients })
  }

  function confirmAdd(note: string) {
    const item = items.find((i) => i.id === customizeItem?.id)
    setCustomizeItem(null)
    if (!item) return
    cart.add({ itemId: item.id, name: item.name, price: item.price, note })
    flash(`${item.name} added to your cart.`)
  }

  // --- manager actions ------------------------------------------------------

  async function addItem() {
    setError(null)
    if (!name || !price) {
      setError('Name and price are required.')
      return
    }
    try {
      await apiFetch('/api/menu-items/', {
        method: 'POST',
        body: JSON.stringify({ name, price, description, is_available: true }),
      })
      setName('')
      setPrice('')
      setDescription('')
      await load()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  function startEdit(item: MenuItem) {
    setEditItem({
      id: item.id,
      name: item.name,
      description: item.description,
      price: item.price,
      ingredients: item.ingredients,
      stock: item.stock,
      is_available: item.is_available,
      category: item.category,
    })
  }

  async function removeItem(id: number) {
    setError(null)
    try {
      await apiFetch(`/api/menu-items/${id}/`, { method: 'DELETE' })
      await load()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  return (
    <section>
      <div className="menu-toolbar">
        <input
          className="search-input"
          placeholder="Search dishes or ingredients…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <div className="chip-row">
          {categories.map((c) => (
            <button
              key={c}
              className={category === c ? 'chip active' : 'chip'}
              onClick={() => setCategory(c)}
            >
              {c !== 'All' && CATEGORY_EMOJI[c] ? `${CATEGORY_EMOJI[c]} ` : ''}
              {c}
            </button>
          ))}
        </div>
      </div>

      {notice && <p className="notice">{notice}</p>}
      {error && <p className="error">{error}</p>}

      {canManage && (
        <div className="card manage-box">
          <h3>Add a dish</h3>
          <div className="form-row">
            <input placeholder="Dish name" value={name} onChange={(e) => setName(e.target.value)} />
            <input placeholder="Price (e.g. 9.50)" value={price} onChange={(e) => setPrice(e.target.value)} />
            <input placeholder="Description" value={description} onChange={(e) => setDescription(e.target.value)} />
            <button onClick={addItem}>Add dish</button>
          </div>
        </div>
      )}

      {loading ? (
        <p>Loading…</p>
      ) : (
        <div className="menu-grid">
          {visible.map((item) => {
            const out = item.stock <= 0 || !item.is_available
            const emoji = CATEGORY_EMOJI[item.category_name ?? ''] ?? '🍽️'
            return (
              <article key={item.id} className={out ? 'dish-card out' : 'dish-card'}>
                <div className="dish-emoji">{emoji}</div>
                <div className="dish-body">
                  <div className="dish-top">
                    <h3>{item.name}</h3>
                    <span className="dish-price">€{item.price}</span>
                  </div>
                  {item.description && <p className="muted">{item.description}</p>}
                  {item.ingredients && (
                    <p className="dish-ings">{item.ingredients}</p>
                  )}
                  <div className="dish-foot">
                    {out ? (
                      <span className="badge out">Sold out</span>
                    ) : (
                      <span className="badge stock-ok">{item.stock} left</span>
                    )}
                    <div className="row-actions">
                      {canManage && (
                        <>
                          <button className="link edit" onClick={() => startEdit(item)}>
                            ✎ Edit
                          </button>
                          <button className="link" onClick={() => removeItem(item.id)}>
                            Delete
                          </button>
                        </>
                      )}
                      <button onClick={() => startAdd(item)} disabled={out}>
                        {out ? 'Unavailable' : 'Add to cart'}
                      </button>
                    </div>
                  </div>
                </div>
              </article>
            )
          })}
          {visible.length === 0 && (
            <p className="muted">Nothing matches your search.</p>
          )}
        </div>
      )}

      <CustomizeModal
        item={customizeItem}
        onClose={() => setCustomizeItem(null)}
        onConfirm={confirmAdd}
      />

      <EditDishModal
        item={editItem}
        categories={allCategories}
        onClose={() => setEditItem(null)}
        onSaved={async () => {
          setEditItem(null)
          flash('Dish updated.')
          await load()
        }}
      />
    </section>
  )
}
