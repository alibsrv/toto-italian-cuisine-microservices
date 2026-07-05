// Authentication state for the whole app.

import { createContext, useContext, useEffect, useState, ReactNode } from 'react'
import { apiFetch, setToken, clearToken, getToken } from './api'

export interface User {
  id: number
  name: string
  email: string
  phone: string
  address: string
  role: string
  is_staff: boolean
  loyalty_points: number
}

interface AuthResponse {
  token: string
  user: User
}

export interface RegisterData {
  name: string
  email: string
  password: string
  password2: string
  phone?: string
  address?: string
}

export interface ProfileUpdate {
  name?: string
  phone?: string
  address?: string
}

export interface ResetData {
  email: string
  phone: string
  new_password: string
  new_password2: string
}

interface AuthContextValue {
  user: User | null
  register: (data: RegisterData) => Promise<void>
  login: (email: string, password: string) => Promise<void>
  logout: () => void
  updateProfile: (data: ProfileUpdate) => Promise<void>
  deleteAccount: () => Promise<void>
  resetPassword: (data: ResetData) => Promise<void>
  refresh: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)

  useEffect(() => {
    if (!getToken()) return
    apiFetch<AuthResponse>('/api/auth/me/')
      .then((r) => setUser(r.user))
      .catch(() => clearToken())
  }, [])

  async function register(data: RegisterData) {
    const r = await apiFetch<AuthResponse>('/api/auth/register/', {
      method: 'POST', body: JSON.stringify(data),
    })
    setToken(r.token)
    setUser(r.user)
  }

  async function login(email: string, password: string) {
    const r = await apiFetch<AuthResponse>('/api/auth/login/', {
      method: 'POST', body: JSON.stringify({ email, password }),
    })
    setToken(r.token)
    setUser(r.user)
  }

  function logout() {
    clearToken()
    setUser(null)
  }

  async function updateProfile(data: ProfileUpdate) {
    const r = await apiFetch<AuthResponse>('/api/auth/me/', {
      method: 'PATCH', body: JSON.stringify(data),
    })
    setUser(r.user)
  }

  async function deleteAccount() {
    await apiFetch('/api/auth/me/', { method: 'DELETE' })
    clearToken()
    setUser(null)
  }

  async function resetPassword(data: ResetData) {
    const r = await apiFetch<AuthResponse>('/api/auth/reset-password/', {
      method: 'POST', body: JSON.stringify(data),
    })
    setToken(r.token)
    setUser(r.user)
  }

  // Re-fetch the current user (e.g. to update loyalty points after an order).
  async function refresh() {
    try {
      const r = await apiFetch<AuthResponse>('/api/auth/me/')
      setUser(r.user)
    } catch {
      /* ignore */
    }
  }

  return (
    <AuthContext.Provider
      value={{
        user, register, login, logout, updateProfile,
        deleteAccount, resetPassword, refresh,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within an AuthProvider')
  return ctx
}
