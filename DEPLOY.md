# Deploy CricLot for a broke friend group (~10 players)

**Recommended:** one person hosts on their laptop; everyone else joins via
Wi‑Fi or a free Cloudflare tunnel. No paid cloud required.

---

## Choose your night

| Situation | Use |
|---|---|
| Everyone in the same house / café Wi‑Fi | **Option A — LAN** |
| Friends joining from other cities | **Option B — Cloudflare Tunnel** |
| You want it online every week without a laptop | **Option C — Oracle free VM** (later) |

Options A and B are what you want for the first auction.

---

## One-time setup (host machine)

Needs: **Python 3.11+**, **Node 20+**, **Caddy**, and for remote friends **cloudflared**.

```bash
# macOS
brew install python@3.12 node caddy cloudflared

# Clone / open the repo
cd /path/to/cric-auction
```

Backend:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
cp -n .env.example .env   # if you don't already have .env
```

Frontend deps:

```bash
cd ../frontend
npm install
```

Make the helper executable:

```bash
chmod +x deploy/game-night.sh
```

---

## Option A — Same Wi‑Fi (simplest)

1. Host runs:

```bash
cd /path/to/cric-auction
./deploy/game-night.sh
```

2. Script prints something like `http://192.168.1.42:8080`.
3. Friends open that URL on their phones/laptops (same Wi‑Fi).
4. Host creates the room → **Copy invite link** (or share the room code).
5. Keep the host laptop **plugged in and awake** until the auction ends.

Firewall tip (macOS): if friends can’t connect, allow incoming for Python/Node/Caddy, or temporarily turn off the firewall for the evening.

---

## Option B — Friends anywhere (free Cloudflare Tunnel)

Same as A, then add a public HTTPS URL in a **second terminal**:

```bash
cloudflared tunnel --url http://localhost:8080
```

Cloudflare prints a URL like:

```text
https://random-words-xxxx.trycloudflare.com
```

Share **that** link with friends (or open it yourself, create a room, then use **Copy invite link** so the invite uses the tunnel host).

Notes:

- Free quick tunnels are enough for one night; the hostname changes each time you restart `cloudflared`.
- Backend already allows `*.trycloudflare.com` origins (CORS).
- UI, API, and WebSockets all go through **port 8080** (Caddy), so one tunnel is enough.
- Do not close the `game-night.sh` or `cloudflared` terminals during the auction.

### Manual start (if you prefer not to use the script)

Terminal 1 — API:

```bash
cd backend
source .venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Terminal 2 — UI (same-origin mode for Caddy):

```bash
cd frontend
NEXT_PUBLIC_API_BASE_URL=same-origin NEXT_PUBLIC_WS_BASE_URL=same-origin npm run dev
```

Terminal 3 — proxy:

```bash
caddy run --config deploy/Caddyfile
```

Terminal 4 — public URL (remote friends only):

```bash
cloudflared tunnel --url http://localhost:8080
```

---

## How the pieces fit

```text
Friends' browsers
        │
        ▼
https://….trycloudflare.com   (or http://LAN_IP:8080)
        │
        ▼
   Caddy :8080
    ├─ /api/*  and /health  →  FastAPI :8000  (bids + WebSocket)
    └─ everything else      →  Next.js :3000  (UI)
```

SQLite file lives on the host (`backend/cric_auction.db`). Back it up if you care about old rooms; for a fresh night you can delete it and start clean.

---

## Checklist before kickoff

- [ ] Host laptop on power; sleep disabled for ~2 hours  
- [ ] `./deploy/game-night.sh` running; open `http://127.0.0.1:8080` yourself first  
- [ ] Create account → create room from catalog → join as host team  
- [ ] Share invite link / tunnel URL in your group chat  
- [ ] Confirm a second phone/laptop can open lobby and see the player pool  
- [ ] Start auction only when everyone has a seat  

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| Friends see UI but can’t log in / bid | Confirm they use the **8080** / tunnel URL, not `:3000` directly |
| WebSocket stuck “Reconnecting” | Tunnel must point at **8080** (Caddy), not 3000 or 8000 alone |
| Login shows **Auth failed** (friend’s phone) | UI was calling `127.0.0.1` on *their* device. Restart with `./deploy/game-night.sh` (kills old Next on :3000). Friends must use the **tunnel / :8080** URL, not your laptop’s localhost |
| CORS errors in browser console | Restart backend after pulling latest (regex for trycloudflare); use same-origin + Caddy |
| Port in use | Quit old `uvicorn` / `node` / `caddy` / `cloudflared` processes |
| Tunnel URL dies mid-auction | Restart `cloudflared`, share the **new** URL; room state is still on the host DB |

---

## Option C — Always-on free VM (optional later)

When you tire of hosting from a laptop:

1. Create an **Oracle Cloud Always Free** ARM VM (Ampere).  
2. Install Docker or Python/Node on the VM.  
3. Run the same three processes (API, Next `build` + `start`, Caddy).  
4. Open ports 80/443 or put Cloudflare Tunnel on the VM for HTTPS without opening ports.

You still pay $0 if you stay in Always Free limits. Set a strong `JWT_SECRET` in `backend/.env` before exposing the VM to the internet.

---

## Cloud deploy (Fly.io / Railway + Vercel)

For an always-on CricLot: **API on Fly.io (or Railway) + UI on Vercel**.

> **One instance, one worker — non-negotiable.** The auction timer runtime and
> the WebSocket hub live in the API process's memory. Two workers or two
> machines = two conflicting versions of the same auction (bids land on one,
> timers fire on the other). Config here pins 1 worker, 1 always-on machine,
> no autoscaling, no scale-to-zero.

### 1. API on Fly.io

```bash
cd backend
fly launch --no-deploy            # keep the existing fly.toml when prompted
fly secrets set JWT_SECRET="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
fly deploy
fly scale count 1                 # never more than 1
fly logs
```

Postgres (recommended over the SQLite fallback — Fly machines have ephemeral disks):

```bash
fly postgres create --name criclot-db
fly postgres attach criclot-db    # sets DATABASE_URL as postgresql://...
# rewrite it for the async driver the app uses:
fly secrets set DATABASE_URL="postgresql+asyncpg://USER:PASSWORD@criclot-db.flycast:5432/criclot_api"
```

The image already includes `asyncpg`. Schema is created on startup, so no
migration step is needed for a fresh database.

### Alternative: API on Railway

`backend/railway.json` builds the same Dockerfile, health-checks `/health`, and
pins `numReplicas: 1`.

```bash
cd backend
railway init
railway add --database postgres
railway variables --set JWT_SECRET="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')" \
                  --set DEBUG=false \
                  --set EXPOSE_PASSWORD_RESET_TOKEN=false \
                  --set DATABASE_URL="postgresql+asyncpg://..."   # from the Postgres plugin
railway up
```

Railway injects `$PORT`; the start command in `railway.json` already uses it.

### 2. UI on Vercel

```bash
cd frontend
vercel link
vercel env add NEXT_PUBLIC_API_BASE_URL production   # https://criclot-api.fly.dev
vercel env add NEXT_PUBLIC_WS_BASE_URL production    # wss://criclot-api.fly.dev
vercel --prod
```

If `NEXT_PUBLIC_WS_BASE_URL` is unset, the UI derives the WS URL from the API
base (`https://` → `wss://`), so setting it is optional but explicit is better.

### 3. CORS

The API and UI are on different domains here, so the backend must name the
Vercel domain explicitly:

```bash
fly secrets set CORS_ORIGINS='["https://criclot.vercel.app","https://criclot.com"]' \
                CORS_ORIGIN_REGEX=""
```

`CORS_ORIGINS` is a JSON list. Clear `CORS_ORIGIN_REGEX` once you no longer
need Cloudflare quick tunnels; it defaults to allowing `*.trycloudflare.com`.

### Environment variables

Backend (Fly secrets / Railway variables):

| Variable | Value | Notes |
|---|---|---|
| `JWT_SECRET` | random 32+ chars | **Required.** App refuses to boot with `DEBUG=false` and the default secret |
| `DEBUG` | `false` | Set in `fly.toml` `[env]` |
| `DATABASE_URL` | `postgresql+asyncpg://…` | Must use the `+asyncpg` driver. Defaults to local SQLite |
| `CORS_ORIGINS` | `["https://your-app.vercel.app"]` | JSON list of exact origins |
| `CORS_ORIGIN_REGEX` | `""` | Empty in production unless you still use tunnels |
| `EXPOSE_PASSWORD_RESET_TOKEN` | `false` | Set in `fly.toml` `[env]` |

Frontend (Vercel project env):

| Variable | Value |
|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | `https://criclot-api.fly.dev` |
| `NEXT_PUBLIC_WS_BASE_URL` | `wss://criclot-api.fly.dev` (optional; derived from the API base) |

Use `same-origin` for either value only when UI and API sit behind one proxy
(the Caddy / tunnel setup above), not on Vercel.

---

## Security (good enough for friends)

- This is a private friend auction, not a public SaaS.
- Change `JWT_SECRET` in `backend/.env` if the URL is shared beyond your group.
- Don’t commit `.env` or `cric_auction.db`.
- Stop the tunnel when the night is over.
- App rate limits + secret stripping are on by default; see [SECURITY.md](./SECURITY.md).

### If you put a real domain online (always-on)

1. Put **Cloudflare** (free) in front with proxied DNS (orange cloud) — unmetered DDoS mitigation.
2. `DEBUG=false`, strong `JWT_SECRET`, `EXPOSE_PASSWORD_RESET_TOKEN=false`.
3. Set `CORS_ORIGINS` to your exact frontend URL(s); clear `CORS_ORIGIN_REGEX` unless you still need tunnels.
4. Prefer Postgres; keep the origin IP private (only Cloudflare → app).

Volumetric DDoS is an **edge** problem. In-app rate limits stop credential stuffing and bid spam; they do not replace Cloudflare.

---

## Local day-to-day (no friends)

You can keep developing without Caddy:

```bash
# backend
cd backend && source .venv/bin/activate && uvicorn app.main:app --reload --port 8000

# frontend (default .env.local → API on :8000)
cd frontend && npm run dev
```
