# Security & DDoS posture

CricLot is built for friend-group auctions first. App-level controls stop casual
abuse; **volumetric DDoS** needs an edge network in front of your origin.

## What the app does today

| Control | Details |
|---|---|
| Secret leakage | `host_key` / team `access_key` only returned to creator, verified host (`X-Host-Key` or room owner JWT), or own team |
| Password reset | Tokens returned in API only when `EXPOSE_PASSWORD_RESET_TOKEN=true` (MVP default). Set `false` for public deploy |
| Rate limits | Per-IP sliding windows on auth, creates, joins, uploads, bids, plus a global API cap |
| WebSocket | Origin must match CORS allowlist/regex; connect + message rate limits; chat/reaction cooldowns |
| Uploads | Max **2MB** for player CSV/XLSX |
| JWT | Refuses to start with default `JWT_SECRET` when `DEBUG=false` |
| Headers | `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`; HSTS when not debug |

## What app rate limits cannot stop

A large L3/L4 or HTTP flood can still exhaust CPU, bandwidth, or connections on
your VPS/laptop. Put **Cloudflare** (orange-cloud DNS) or another CDN/WAF in
front:

- Free plan includes **unmetered DDoS mitigation** (L3–L7)
- Proxy WebSockets (enable orange cloud); WAF/rate rules apply to the **upgrade**
  request, not every WS frame — keep in-app WS limits
- Prefer `CF-Connecting-IP` (we already read it) so rate limits see the real client
- Lock CORS to your real origins; disable `CORS_ORIGIN_REGEX` for `*.trycloudflare.com` on a permanent domain
- Never expose the origin IP (firewall SSH; only Cloudflare can hit 80/443)

## Public deploy checklist

1. `DEBUG=false`
2. Strong unique `JWT_SECRET` (32+ random bytes)
3. `EXPOSE_PASSWORD_RESET_TOKEN=false` (add email later, or ops-issued resets)
4. Postgres instead of SQLite for multi-user always-on
5. Cloudflare (or equivalent) in front; tight `CORS_ORIGINS`
6. Stop tunnels when the auction night ends

## Residual risks (accepted for MVP / later)

- Open auction WebSocket for spectators (no JWT on connect) — mitigated by origin + rate limits; tighten with room tokens later
- Access keys in URL query strings for team/host consoles — convenient for share links; prefer header-only later
- Single-process in-memory rate limits — reset on restart; use Redis when multi-worker
- No email verification / MFA — fine for friend groups
- Voice WebRTC signaling is open to room subscribers — keep rooms invite-only via codes
