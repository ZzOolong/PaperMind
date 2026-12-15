const key = 'papermind.access-token'
let cached: string | null | undefined

export function accessToken(): string | null {
  if (cached === undefined) {
    try {
      cached = sessionStorage.getItem(key)
    } catch {
      cached = null
    }
  }
  return cached
}

export function setAccessToken(token: string | null): void {
  cached = token
  try {
    if (token) sessionStorage.setItem(key, token)
    else sessionStorage.removeItem(key)
  } catch {
    // Keep the current tab usable when storage is unavailable.
  }
}

export function hasExpired(token: string): boolean {
  const payload = token.split('.')[1]
  if (!payload) return false
  try {
    const claims: unknown = JSON.parse(atob(payload.replace(/-/g, '+').replace(/_/g, '/')))
    return typeof claims === 'object' && claims !== null && 'exp' in claims
      && typeof claims.exp === 'number' && claims.exp * 1000 <= Date.now()
  } catch {
    // The API is responsible for validating the token and its signature.
    return false
  }
}
