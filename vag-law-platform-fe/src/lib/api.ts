import type { AuthResponse } from "./types";

const API_URL = "/api/v1";
const TOKEN_KEY = "vag_access_token";

export const authStore = {
  get: () => (typeof window === "undefined" ? null : localStorage.getItem(TOKEN_KEY)),
  set: (token: string) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = authStore.get();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData))
    headers.set("Content-Type", "application/json");
  const response = await fetch(`${API_URL}${path}`, { ...init, headers });
  if (!response.ok) {
    let message = `Yêu cầu thất bại (${response.status})`;
    try {
      message = errorDetail((await response.json()).detail) ?? message;
    } catch {}
    if (response.status === 401 && path !== "/auth/login") {
      // The session expired or the token was revoked: start over from the login page.
      authStore.clear();
      if (typeof window !== "undefined" && window.location.pathname !== "/login") {
        // Outside React there is no router; a full navigation also drops stale page state.
        // eslint-disable-next-line @next/next/no-location-assign-relative-destination
        window.location.assign("/login");
      }
    }
    throw new Error(message);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

/** FastAPI returns either a string or a list of validation errors in `detail`. */
function errorDetail(detail: unknown): string | undefined {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => (item && typeof item === "object" && "msg" in item ? String(item.msg) : ""))
      .filter(Boolean);
    return messages.length ? messages.join("; ") : undefined;
  }
  return undefined;
}

export async function login(email: string, password: string): Promise<AuthResponse> {
  const form = new URLSearchParams({ username: email, password });
  const result = await api<AuthResponse>("/auth/login", { method: "POST", body: form });
  authStore.set(result.access_token);
  return result;
}

export async function register(
  fullName: string,
  email: string,
  password: string,
): Promise<AuthResponse> {
  const result = await api<AuthResponse>("/auth/register", {
    method: "POST",
    body: JSON.stringify({ full_name: fullName, email, password }),
  });
  authStore.set(result.access_token);
  return result;
}
