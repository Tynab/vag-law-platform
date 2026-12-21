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
      message = (await response.json()).detail ?? message;
    } catch {}
    if (response.status === 401) authStore.clear();
    throw new Error(message);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export async function login(email: string, password: string): Promise<AuthResponse> {
  const form = new URLSearchParams({ username: email, password });
  const result = await api<AuthResponse>("/auth/login", { method: "POST", body: form });
  authStore.set(result.access_token);
  return result;
}
