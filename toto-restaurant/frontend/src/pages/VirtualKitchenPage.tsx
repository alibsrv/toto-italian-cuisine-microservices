// The chefs' virtual kitchen (chef + manager only).
//
// Two views of the same stockpile:
//   1. "What can we cook?" — for every dish with a recipe, how many portions
//      the current ingredients allow and which ingredient runs out first.
//   2. The stockpile itself — every ingredient with a level bar, a low-stock
//      flag, and +/− restock buttons.
// Ordering draws ingredients down automatically (see the order serializer),
// so this page always reflects what is really left in the kitchen.

import { useCallback, useEffect, useState } from 'react'
import { apiFetch } from '../lib/api'

interface Ingredient {
  id: number
  name: string
  unit: string
  quantity: number
  low_stock_threshold: number
  is_low: boolean
}

interface RecipeLine {
  id: number
  ingredient_id: number
  ingredient: string
  amount: number
  unit: string
}

interface Dish {
  id: number
  name: string
  stock: number
  portions_possible: number | null
  limited_by: string | null
  recipe: RecipeLine[]
}

export default function VirtualKitchenPage() {
  const [ingredients, setIngredients] = useState<Ingredient[]>([])
  const [dishes, setDishes] = useState<Dish[]>([])
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    try {
      const data = await apiFetch<{ ingredients: Ingredient[]; dishes: Dish[] }>(
        '/api/kitchen/overview/',
      )
      setIngredients(data.ingredients)
      setDishes(data.dishes)
      setError(null)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setLoading(false)
    }
  }, [])

  // Refresh every 15 s so incoming orders show up without a manual reload.
  useEffect(() => {
    load()
    const id = window.setInterval(load, 15000)
    return () => window.clearInterval(id)
  }, [load])

  async function adjust(ing: Ingredient, delta: number) {
    setError(null)
    try {
      await apiFetch(`/api/ingredients/${ing.id}/adjust/`, {
        method: 'POST',
        body: JSON.stringify({ delta }),
      })
      await load()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  // --- recipe editing: connect/disconnect ingredients per dish -------------
  const [addFor, setAddFor] = useState<number | null>(null) // dish id being edited
  const [addIngId, setAddIngId] = useState<number | ''>('')
  const [addAmount, setAddAmount] = useState('')

  async function addRecipeLine(dishId: number) {
    setError(null)
    try {
      await apiFetch('/api/recipe-items/', {
        method: 'POST',
        body: JSON.stringify({
          menu_item: dishId,
          ingredient: addIngId,
          amount: parseFloat(addAmount),
        }),
      })
      setAddIngId('')
      setAddAmount('')
      setAddFor(null)
      await load()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  async function removeRecipeLine(lineId: number) {
    setError(null)
    try {
      await apiFetch(`/api/recipe-items/${lineId}/`, { method: 'DELETE' })
      await load()
    } catch (e) {
      setError((e as Error).message)
    }
  }

  // Restock step scaled to the unit: whole pieces vs. fractions of a kg/L.
  function step(ing: Ingredient): number {
    return ing.unit === 'pcs' || ing.unit === 'bunch' ? 5 : 0.5
  }

  // Bar width: full at 4× the low-stock threshold — a simple, explainable
  // visual scale ("green until you near the reorder point").
  function level(ing: Ingredient): number {
    const full = Math.max(ing.low_stock_threshold * 4, 0.001)
    return Math.min(100, Math.round((ing.quantity / full) * 100))
  }

  const lowCount = ingredients.filter((i) => i.is_low).length

  if (loading) return <p>Loading…</p>

  return (
    <section>
      {error && <p className="error">{error}</p>}

      <div className="card kitchen-block">
        <div className="kitchen-head">
          <h2>Dishes & recipes</h2>
          <button className="ghost" onClick={load}>
            ↻ Refresh
          </button>
        </div>
        <p className="muted">
          Every recipe line connects a dish to the shared stockpile — ordering
          a dish spends all of its connected ingredients, and one ingredient
          (dough, mozzarella…) can serve many dishes.
        </p>
        <div className="cook-grid">
          {dishes.map((d) => {
            const hasRecipe = d.portions_possible !== null
            const critical = hasRecipe && (d.portions_possible ?? 0) <= 5
            // Ingredients not yet part of this dish's recipe.
            const usedIds = new Set(d.recipe.map((r) => r.ingredient_id))
            const addable = ingredients.filter((i) => !usedIds.has(i.id))
            return (
              <div key={d.id} className={critical ? 'cook-card critical' : 'cook-card'}>
                <div className="cook-count">{hasRecipe ? d.portions_possible : '—'}</div>
                <div className="cook-body">
                  <strong>{d.name}</strong>
                  <span className="muted">
                    {hasRecipe ? 'portions possible' : 'no recipe yet'}
                  </span>
                  {d.limited_by && (
                    <span className="cook-limit">limited by {d.limited_by}</span>
                  )}

                  <ul className="recipe-lines">
                    {d.recipe.map((r) => (
                      <li key={r.id}>
                        {r.amount} {r.unit} {r.ingredient}
                        <button
                          className="link recipe-x"
                          title="Remove from recipe"
                          onClick={() => removeRecipeLine(r.id)}
                        >
                          ✕
                        </button>
                      </li>
                    ))}
                  </ul>

                  {addFor === d.id ? (
                    <div className="recipe-add">
                      <select
                        value={addIngId}
                        onChange={(e) =>
                          setAddIngId(e.target.value === '' ? '' : Number(e.target.value))
                        }
                      >
                        <option value="">ingredient…</option>
                        {addable.map((i) => (
                          <option key={i.id} value={i.id}>
                            {i.name} ({i.unit})
                          </option>
                        ))}
                      </select>
                      <input
                        type="number"
                        min="0"
                        step="0.01"
                        placeholder="per portion"
                        value={addAmount}
                        onChange={(e) => setAddAmount(e.target.value)}
                      />
                      <button
                        onClick={() => addRecipeLine(d.id)}
                        disabled={addIngId === '' || !(parseFloat(addAmount) > 0)}
                      >
                        Add
                      </button>
                      <button className="link" onClick={() => setAddFor(null)}>
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <button className="link recipe-add-btn" onClick={() => setAddFor(d.id)}>
                      + connect ingredient
                    </button>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      </div>

      <div className="card kitchen-block">
        <h2>
          Stockpile
          {lowCount > 0 && (
            <span className="badge out low-count">{lowCount} low</span>
          )}
        </h2>
        <div className="ing-list">
          {ingredients.map((ing) => (
            <div key={ing.id} className="ing-row">
              <div className="ing-name">
                {ing.name}
                {ing.is_low && <span className="badge out">Low</span>}
              </div>
              <div className="ing-bar">
                <div
                  className={ing.is_low ? 'ing-fill low' : 'ing-fill'}
                  style={{ width: `${level(ing)}%` }}
                />
              </div>
              <div className="ing-qty">
                {ing.quantity % 1 === 0 ? ing.quantity : ing.quantity.toFixed(2)}{' '}
                {ing.unit}
              </div>
              <div className="qty-step">
                <button onClick={() => adjust(ing, -step(ing))}>−</button>
                <button onClick={() => adjust(ing, step(ing))}>+</button>
              </div>
            </div>
          ))}
        </div>
        <p className="muted ing-hint">
          − / + adjust by {`5 pcs or 0.5 kg/L`}. Levels also fall automatically
          as orders come in.
        </p>
      </div>
    </section>
  )
}
