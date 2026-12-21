import type { AuthResponse, User } from "./types";

const API_URL = "/api/v1";

type ApiOptions = RequestInit & {
  /** Send the browser to /login when the session is missing or expired (default true). */
  redirectOnUnauthorized?: boolean;
};

/**
 * Calls the backend through the Next.js proxy. The session lives in an httpOnly cookie that
 * the proxy turns into an Authorization header, so no token is ever readable from JavaScript.
 */
export async function api<T>(path: string, options: ApiOptions = {}): Promise<T> {
  const { redirectOnUnauthorized = true, ...init } = options;
  const headers = new Headers(init.headers);
  // FormData and URLSearchParams set their own multipart / form-urlencoded content type.
  if (typeof init.body === "string" && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    headers,
    credentials: "same-origin",
  });
  if (!response.ok) {
    let message = `Yêu cầu thất bại (${response.status})`;
    try {
      message = errorDetail((await response.json()).detail) ?? message;
    } catch {}
    if (response.status === 401 && redirectOnUnauthorized && !path.startsWith("/auth/login")) {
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
export function errorDetail(detail: unknown): string | undefined {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => (item && typeof item === "object" && "msg" in item ? String(item.msg) : ""))
      .filter(Boolean);
    return messages.length ? messages.join("; ") : undefined;
  }
  return undefined;
}

export function login(email: string, password: string): Promise<AuthResponse> {
  const body = new URLSearchParams({ username: email, password });
  return api<AuthResponse>("/auth/login", { method: "POST", body });
}

export function register(fullName: string, email: string, password: string): Promise<AuthResponse> {
  return api<AuthResponse>("/auth/register", {
    method: "POST",
    body: JSON.stringify({ full_name: fullName, email, password }),
  });
}

export function logout(): Promise<void> {
  return api<void>("/auth/logout", { method: "POST", redirectOnUnauthorized: false });
}

/** The signed-in user, or null when there is no valid session. Never redirects. */
export async function currentUser(): Promise<User | null> {
  try {
    return await api<User>("/auth/me", { redirectOnUnauthorized: false });
  } catch {
    return null;
  }
}
