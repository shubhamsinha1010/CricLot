/**
 * API / WS bases.
 *
 * - Local laptop: http://127.0.0.1:8000 (from .env.local)
 * - Game night via Caddy (:8080) or Cloudflare Tunnel: same host as the UI
 *
 * If the page is opened on a non-loopback host but env still points at
 * 127.0.0.1/localhost, we force same-origin so remote friends don't call
 * *their* loopback (which caused "Auth failed" over the tunnel).
 */
function configuredApiBase(): string {
  const raw = process.env.NEXT_PUBLIC_API_BASE_URL;
  if (raw === "same-origin" || raw === "") return "";
  return raw ?? "http://127.0.0.1:8000";
}

function isLoopbackHost(hostname: string): boolean {
  return hostname === "localhost" || hostname === "127.0.0.1" || hostname === "::1";
}

function pointsAtLoopback(url: string): boolean {
  return (
    url.includes("://127.0.0.1") ||
    url.includes("://localhost") ||
    url.includes("://[::1]")
  );
}

export function getApiBaseUrl(): string {
  const configured = configuredApiBase();
  if (configured === "") return "";
  if (typeof window === "undefined") return configured;
  if (!isLoopbackHost(window.location.hostname) && pointsAtLoopback(configured)) {
    return "";
  }
  return configured;
}

/** Resolved at call time (browser-safe). Prefer this over API_BASE_URL in fetches. */
export const API_BASE_URL = configuredApiBase();

export function getWsBaseUrl(): string {
  const rawWs = process.env.NEXT_PUBLIC_WS_BASE_URL;
  if (rawWs && rawWs !== "same-origin") {
    if (
      typeof window !== "undefined" &&
      !isLoopbackHost(window.location.hostname) &&
      pointsAtLoopback(rawWs)
    ) {
      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      return `${protocol}//${window.location.host}`;
    }
    return rawWs;
  }
  const api = getApiBaseUrl();
  if (api === "") {
    if (typeof window === "undefined") return "";
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    return `${protocol}//${window.location.host}`;
  }
  return api.replace(/^http/, "ws");
}

/** @deprecated Prefer getWsBaseUrl() */
export const WS_BASE_URL =
  process.env.NEXT_PUBLIC_WS_BASE_URL &&
  process.env.NEXT_PUBLIC_WS_BASE_URL !== "same-origin"
    ? process.env.NEXT_PUBLIC_WS_BASE_URL
    : API_BASE_URL === ""
      ? ""
      : API_BASE_URL.replace(/^http/, "ws");
