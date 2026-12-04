const ACCESS_TOKEN_KEY = "linkpulse_access_token";

let inMemoryAccessToken: string | null = null;

export function getAccessToken(): string | null {
  if (inMemoryAccessToken) return inMemoryAccessToken;
  if (typeof window !== "undefined") {
    try {
      const stored = window.sessionStorage.getItem(ACCESS_TOKEN_KEY);
      if (stored) {
        inMemoryAccessToken = stored;
        return stored;
      }
    } catch {
      return null;
    }
  }
  return null;
}

export function setAccessToken(token: string | null): void {
  inMemoryAccessToken = token;
  if (typeof window !== "undefined") {
    try {
      if (token) {
        window.sessionStorage.setItem(ACCESS_TOKEN_KEY, token);
      } else {
        window.sessionStorage.removeItem(ACCESS_TOKEN_KEY);
      }
    } catch {
      // Ignore storage access errors in restricted environments
    }
  }
}

export function clearAuthSession(): void {
  setAccessToken(null);
}
