// Tiny fetch wrapper. The browser only ever talks to the gateway, whose URL
// comes from VITE_API_URL (set in docker-compose) and defaults to localhost.
// It attaches the auth token (if logged in) and turns Django REST error
// bodies into readable messages.
export const API_BASE =
  (import.meta.env.VITE_API_URL as string | undefined) ?? 'http://localhost:8000'

const TOKEN_KEY = 'toto_token'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}
export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token)
}
export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY)
}

// DRF errors look like {"detail": "..."} or {"email": ["already exists"]}.
// Flatten either shape into a single readable string.
function readError(data: unknown, status: number): string {
  if (data && typeof data === 'object') {
    const obj = data as Record<string, unknown>
    if (typeof obj.detail === 'string') return obj.detail
    const parts: string[] = []
    for (const [field, val] of Object.entries(obj)) {
      const msg = Array.isArray(val) ? val.join(' ') : String(val)
      parts.push(field === 'non_field_errors' ? msg : `${field}: ${msg}`)
    }
    if (parts.length) return parts.join('\n')
  }
  return `HTTP ${status}`
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((init?.headers as Record<string, string>) ?? {}),
  }
  const token = getToken()
  if (token) headers['Authorization'] = `Token ${token}`

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers })
  if (!res.ok) {
    let message = `HTTP ${res.status}`
    try {
      message = readError(await res.json(), res.status)
    } catch {
      const text = await res.text().catch(() => '')
      if (text) message = text
    }
    throw new Error(message)
  }
  if (res.status === 204) return undefined as T
  return res.json() as Promise<T>
}
