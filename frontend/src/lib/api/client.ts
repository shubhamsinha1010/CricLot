import { getApiBaseUrl } from "@/lib/config";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const TOKEN_KEY = "cric-auction:token";
const USER_KEY = "cric-auction:user";

export type AuthUser = { id: number; username: string };

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser(): AuthUser | null {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as AuthUser;
  } catch {
    return null;
  }
}

export const AUTH_CHANGE_EVENT = "cric-auction:auth-change";

function notifyAuthChange() {
  window.dispatchEvent(new Event(AUTH_CHANGE_EVENT));
}

export function persistAuth(token: string, user: AuthUser) {
  window.localStorage.setItem(TOKEN_KEY, token);
  window.localStorage.setItem(USER_KEY, JSON.stringify(user));
  notifyAuthChange();
}

export function clearAuth() {
  window.localStorage.removeItem(TOKEN_KEY);
  window.localStorage.removeItem(USER_KEY);
  notifyAuthChange();
}

// Our own validators already name the field; Pydantic's built-in ones do not.
function readableError(e: { msg: string; loc?: (string | number)[] }): string {
  if (e.msg.startsWith("Value error, ")) return e.msg.slice(13);
  const field = String(e.loc?.at(-1) ?? "").replaceAll("_", " ");
  return field ? `${field[0].toUpperCase()}${field.slice(1)}: ${e.msg}` : e.msg;
}

type HeadersInitLoose = Record<string, string>;

export async function apiRequest<T>(
  path: string,
  options: {
    method?: string;
    body?: unknown;
    formData?: FormData;
    hostKey?: string;
    teamKey?: string;
    auth?: boolean;
  } = {},
): Promise<T> {
  const headers: HeadersInitLoose = {
    Accept: "application/json",
  };
  if (options.body !== undefined && !options.formData) {
    headers["Content-Type"] = "application/json";
  }
  if (options.hostKey) {
    headers["X-Host-Key"] = options.hostKey;
  }
  if (options.teamKey) {
    headers["X-Team-Key"] = options.teamKey;
  }
  if (options.auth !== false) {
    const token = getStoredToken();
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
  }

  const method =
    options.method ??
    (options.body !== undefined || options.formData !== undefined
      ? "POST"
      : "GET");

  const response = await fetch(`${getApiBaseUrl()}${path}`, {
    method,
    headers,
    body: options.formData
      ? options.formData
      : options.body !== undefined
        ? JSON.stringify(options.body)
        : undefined,
    cache: "no-store",
  });

  if (!response.ok) {
    // statusText is empty over HTTP/2, so always keep a readable fallback.
    let detail = `Server error (${response.status}). Please try again.`;
    let code: string | undefined;
    try {
      const data = (await response.json()) as {
        detail?: string | { msg: string; loc?: (string | number)[] }[];
        code?: string;
      };
      // Validation errors (422) arrive as a list, not a string.
      detail = Array.isArray(data.detail)
        ? data.detail.map(readableError).join(". ")
        : (data.detail ?? detail);
      code = data.code;
    } catch {
      /* ignore */
    }
    // The header trusts localStorage, so drop a token the server no longer accepts.
    if (detail === "Authentication required" && headers.Authorization) {
      clearAuth();
      detail = "Your login expired. Please log in again.";
    }
    throw new ApiError(detail, response.status, code);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}
