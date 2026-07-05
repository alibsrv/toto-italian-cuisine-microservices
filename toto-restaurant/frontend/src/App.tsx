import { useEffect, useState } from 'react'
import { apiFetch } from './lib/api'
import { AuthProvider, useAuth } from './lib/auth'
import { CartProvider } from './lib/cart'
import AuthModal from './components/AuthModal'
import CartDrawer from './components/CartDrawer'
import MenuPage from './pages/MenuPage'
import ProfilePage from './pages/ProfilePage'
import KitchenPage from './pages/KitchenPage'
import VirtualKitchenPage from './pages/VirtualKitchenPage'
import DeliveryPage from './pages/DeliveryPage'
import OrdersPage from './pages/OrdersPage'
import LoyaltyPage from './pages/LoyaltyPage'
import ReservationsPage from './pages/ReservationsPage'

function HealthBar() {
  const [crow, setCrow] = useState<string>('checking…')
  const [backend, setBackend] = useState<string>('checking…')

  useEffect(() => {
    apiFetch<{ status: string }>('/api/crow/health')
      .then((r) => setCrow(`C++ Crow: ${r.status}`))
      .catch(() => setCrow('C++ Crow: unreachable'))
    apiFetch<unknown[]>('/api/menu-items/')
      .then((items) => setBackend(`Django backend: ok (${items.length} items)`))
      .catch(() => setBackend('Django backend: unreachable'))
  }, [])

  return (
    <div className="healthbar">
      <span className="dot" /> {backend}
      <span className="sep">·</span>
      <span className="dot" /> {crow}
    </div>
  )
}

function Header({ onOpenAuth, onHome }: { onOpenAuth: () => void; onHome: () => void }) {
  const { user, logout } = useAuth()
  const roleTag = user && user.role && user.role !== 'customer' ? ` (${user.role})` : ''
  return (
    <header className="topbar">
      <div className="brand-box" onClick={onHome}>
        <h1 className="brand">🍝 Toto Italian Cuisine</h1>
        <span className="tagline">Autentica cucina italiana · Eisenbahnstraße 15, Leipzig</span>
      </div>
      <div className="topbar-right">
        <HealthBar />
        {user ? (
          <div className="user-box">
            <span className="hi">
              Hi, {user.name || user.email}
              {roleTag}
              {user.role === 'customer' && (
                <span className="pts-chip">{user.loyalty_points} pts</span>
              )}
            </span>
            <button className="link" onClick={logout}>
              Log out
            </button>
          </div>
        ) : (
          <button className="ghost" onClick={onOpenAuth}>
            Log in / Sign up
          </button>
        )}
      </div>
    </header>
  )
}

type View =
  | 'menu'
  | 'profile'
  | 'kitchen'
  | 'stock'
  | 'delivery'
  | 'orders'
  | 'rewards'
  | 'dinein'

function Shell() {
  const { user } = useAuth()
  const [authOpen, setAuthOpen] = useState(false)
  const [authMsg, setAuthMsg] = useState<string | undefined>(undefined)
  const [notice, setNotice] = useState<string | null>(null)
  const [view, setView] = useState<View>('menu')

  function requireAuth(message?: string) {
    setAuthMsg(message)
    setAuthOpen(true)
  }

  function flash(message: string) {
    setNotice(message)
    window.setTimeout(() => setNotice(null), 3500)
  }

  const role = user?.role
  const canKitchen = role === 'manager' || role === 'chef'
  const canDeliver = role === 'manager' || role === 'driver'

  useEffect(() => {
    if (!user && view !== 'menu') setView('menu')
    if ((view === 'kitchen' || view === 'stock') && !canKitchen) setView('menu')
    if (view === 'delivery' && !canDeliver) setView('menu')
  }, [user, view, canKitchen, canDeliver])

  function navBtn(target: View, label: string) {
    return (
      <button
        className={view === target ? 'nav-link active' : 'nav-link'}
        onClick={() => setView(target)}
      >
        {label}
      </button>
    )
  }

  return (
    <div className="app">
      <Header onOpenAuth={() => requireAuth()} onHome={() => setView('menu')} />

      {user && (
        <nav className="nav">
          {navBtn('menu', 'Menu')}
          {navBtn('dinein', 'Dine in')}
          {navBtn('orders', 'My orders')}
          {navBtn('rewards', 'Rewards')}
          {canKitchen && navBtn('kitchen', 'Kitchen')}
          {canKitchen && navBtn('stock', 'Stockpile')}
          {canDeliver && navBtn('delivery', 'Deliveries')}
          {navBtn('profile', 'My profile')}
        </nav>
      )}

      {notice && <p className="notice">{notice}</p>}

      <main>
        {view === 'menu' && <MenuPage onRequireAuth={requireAuth} />}
        {view === 'dinein' && <ReservationsPage />}
        {view === 'orders' && <OrdersPage />}
        {view === 'rewards' && <LoyaltyPage />}
        {view === 'profile' && <ProfilePage onDone={() => setView('menu')} />}
        {view === 'kitchen' && <KitchenPage />}
        {view === 'stock' && <VirtualKitchenPage />}
        {view === 'delivery' && <DeliveryPage />}
      </main>

      {/* The cart lives outside <main> so it follows the user across pages. */}
      <CartDrawer onRequireAuth={requireAuth} onNotice={flash} />

      <AuthModal open={authOpen} onClose={() => setAuthOpen(false)} message={authMsg} />
    </div>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <CartProvider>
        <Shell />
      </CartProvider>
    </AuthProvider>
  )
}
