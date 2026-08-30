# CricLot

**Live cricket player auctions for private leagues** — create a room, share a code, bid in real time, and leave with full squads.

Built as a playable product (not a demo CRUD app): multi-role consoles, a server-authoritative auction engine, and WebSocket fan-out so every client stays in sync.


[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
[![Backend](https://img.shields.io/badge/Backend-FastAPI-009688.svg)](./backend)
[![Frontend](https://img.shields.io/badge/Frontend-Next.js_15-black.svg)](./frontend)
[![DeepWiki](https://img.shields.io/badge/Docs-DeepWiki-blue.svg)](https://deepwiki.com/shubhamsinha1010/CricLot)

---

## Links

- **Case study:** https://shubhamsinha1010.github.io/work/criclot.html
- **DeepWiki:** https://deepwiki.com/shubhamsinha1010/CricLot

---

## Why this project

Friend-league auctions usually die in spreadsheets: timers drift, budgets go wrong, and half the room refreshes the wrong tab.

CricLot keeps **one server as the source of truth** for the current player, hold timer, bids, purses, and squads — so host, owners, and a display board stay aligned without refresh hacks.

---

## Product loop

```mermaid
flowchart LR
  A[Sign up / log in] --> B[Create room from catalog<br/>or join with code]
  B --> C[Lobby: teams join<br/>browse player pool]
  C --> D[Host starts auction]
  D --> E[Lot loop: bid → sold/unsold]
  E --> F{Pool done?}
  F -->|No| E
  F -->|Yes| G[Scoreboard:<br/>standings + sold/unsold]
  G --> H{Unsold left?}
  H -->|Host starts round| E
  H -->|Done| I[Final squads]
```

1. Sign up / log in  
2. Create a room from a league catalog (or join with a code)  
3. Friends claim team names; browse the player pool in lobby  
4. Host starts the auction  
5. Players come up one-by-one; teams bid live  
6. Sold / unsold → next lot → pool exhausted  
7. Review **scoreboard** (standings, sold list, unsold list)  
8. Optional: host starts an **unsold re-auction** round  

More product detail: [PRODUCT.md](./PRODUCT.md) · generated wiki: [DeepWiki](https://deepwiki.com/shubhamsinha1010/CricLot)

---

## Roles & entry points

| Role | What they do | UI route |
|---|---|---|
| **Host** | Create room, start/pause, force settle, re-auction unsold | `/auctions/[id]/host` |
| **Team owner** | Bid, pause (limited), watch purse + squad + bid feed | `/auctions/[id]/team` |
| **Spectator / display** | Read-only live board for TV / second screen | `/auctions/[id]/display` |
| **Anyone** | Standings + sold/unsold lists | `/auctions/[id]/scoreboard` |

Lobby / rooms: `/rooms`, `/rooms/[code]`, `/join` · Catalog: `/catalog` · Fixtures hub: `/fixtures`

---

## Highlights (engineering)

| Area | What you’ll find in the code |
|---|---|
| **Realtime auction engine** | Lot lifecycle, hold timer (resets on bid), sold/unsold reveal beat |
| **Concurrency-safe bidding** | Validates purse, increment, squad cap, “already leading”; persists every bid |
| **Multi-screen UX** | Host / team / display consoles + scoreboard with sold & unsold lists |
| **Unsold re-auction** | After first pass, host can re-queue unsold players for another live round |
| **Rooms & auth** | JWT accounts, room codes, lobby prep (pool browse, kick, invite link) |
| **Catalog-first setup** | Curated league JSON → import full pool (no paid API required for MVP) |
| **Role-based access** | Host / team / display resolved server-side; host routes 403 for team keys |
| **Tested end-to-end** | Full host flow, WS broadcast, timer reset + auto-settle, purse rules (`backend/tests`) |
| **Architecture** | FastAPI `api → services → repositories → models`; Next.js feature modules |
| **Ops for real play** | Cloud deploy (Fly/Railway + Vercel) or LAN / Cloudflare Tunnel — [DEPLOY.md](./DEPLOY.md) |

Money is stored as **integer Lakhs** (no floats).

---

## Architecture

```mermaid
flowchart TB
  subgraph clients [Browsers]
    H[Host console]
    T[Team consoles]
    D[Display / scoreboard]
  end

  subgraph edge [Optional game-night edge]
    Caddy[Caddy :8080]
    CF[Cloudflare Tunnel]
  end

  subgraph backend [backend/]
    API[FastAPI REST]
    WS[WebSocket hub]
    Eng[AuctionEngine]
    Repo[Repositories]
    DB[(SQLite)]
  end

  H & T & D --> Caddy
  Caddy --> CF
  Caddy --> API
  Caddy --> WS
  H & T -->|bids / control| API
  H & T & D -->|subscribe| WS
  API --> Eng
  Eng --> Repo
  Repo --> DB
  Eng -->|broadcast AuctionState| WS
```

**Realtime contract:** the server owns the timer and current lot. Clients render `AuctionState` snapshots over WebSocket; bid attempts are validated server-side.

Deeper dive — bid sequence, timer design, role matrix, deploy topology: **[docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)**

### Backend layering

```text
api/v1/          thin routers + WS endpoint
services/        AuctionEngine, rooms, catalog, auth
repositories/    SQLAlchemy persistence only
models/          ORM
schemas/         Pydantic DTOs (incl. AuctionState)
realtime/        AuctionHub + in-process timer runtime
data/catalog/    curated tournaments.json + fixtures
```

### Frontend layout

```text
app/             routes only (App Router pages)
features/        auction, rooms, auth, catalog, fixtures, tournament
shared/          UI primitives + format helpers
lib/             API client, config, types
```

---

## Auction state machine

```mermaid
stateDiagram-v2
  [*] --> pending: create auction
  pending --> live: host start (≥2 teams)
  live --> paused: host/team pause
  paused --> live: resume
  live --> completed: no queued lots left
  completed --> live: host re-auction unsold
  completed --> [*]
```

### Lot loop (while `live`)

```mermaid
flowchart TD
  Q[Next queued player] --> O[Lot open + hold timer]
  O -->|new bid| O
  O -->|timer / force settle| R{Any leading bid?}
  R -->|Yes| S[Sold: deduct purse<br/>assign player]
  R -->|No| U[Unsold]
  S --> V[Reveal beat ~3s]
  U --> V
  V --> N{More queued?}
  N -->|Yes| Q
  N -->|No| C[Auction completed]
```

Default economics (configurable at tournament create): **200L** purse · **1L** base · **+1 / +5 / +10L** raises · **30s** hold · **max 13** squad · **5** team pauses.

---

## Tech stack

| Layer | Choice |
|---|---|
| Backend | **Python 3.12+**, **FastAPI**, SQLAlchemy 2.x (async) |
| DB | **SQLite** (+ aiosqlite) for local / friend-group MVP |
| Realtime | In-process **WebSocket** hub (`AuctionHub` + timer runtime) |
| Auth | JWT (users) · optional `X-Host-Key` / `X-Team-Key` |
| Frontend | **Next.js 15** (App Router), TypeScript, Tailwind CSS |
| Catalog | Local JSON under `backend/app/data/catalog/` |
| Proxy / share | Caddy + Cloudflare Tunnel ([DEPLOY.md](./DEPLOY.md)) |

---

## Repo layout

```text
backend/     FastAPI app (engine, rooms, catalog, WS)
frontend/    Next.js UI (lobby, consoles, scoreboard)
deploy/      Caddyfile + game-night helper script
PRODUCT.md   Scope, rules, roadmap
DEPLOY.md    Free hosting for friend auctions
```

---

## Quick start

**Prereqs:** Python 3.12+, Node 20+

```bash
# Backend
cd backend
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env               # set JWT_SECRET for anything shared
uvicorn app.main:app --reload --port 8000

# Frontend (second terminal)
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

Open **http://localhost:3000**

For a public deploy, set `NEXT_PUBLIC_SITE_URL=https://your-domain.com` in the frontend env so sitemap, canonical URLs, and Open Graph tags use the real origin.

---

## Tests & load

```bash
cd backend && pytest                                   # unit + end-to-end suite
python backend/scripts/ws_load_test.py --teams 50      # WS fan-out under 50 bidders
cd frontend && npm run lint && npm run build           # what CI checks
```

The end-to-end suite (`backend/tests/test_e2e_auction.py`) covers the full host
flow, multi-client WebSocket broadcast, hold-timer reset + auto-settle on
expiry, purse/increment/squad validation, and the host/team/display role
matrix. CI runs it on every push and PR.

---

Cloud deploy (Fly/Railway API + Vercel frontend) and friend-group / tunnel
hosting: **[DEPLOY.md](./DEPLOY.md)**  
One-command local share night: `./deploy/game-night.sh` then optional `cloudflared tunnel --url http://localhost:8080`

---

## Screenshots

> Drop 2–3 GIFs or screenshots here (lobby → live bid → sold beat). Visuals help recruiters more than another paragraph.

| Lobby | Team console | Display / scoreboard |
|---|---|---|
| _add image_ | _add image_ | _add image_ |

---

## Docs

| Doc | Contents |
|---|---|
| [PRODUCT.md](./PRODUCT.md) | Problem, features, default rules, roadmap |
| [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md) | Components, bid sequence, timers, role matrix, deploy topology |
| [docs/DEMO.md](./docs/DEMO.md) | 2-minute demo script (what to click, what to say) |
| [DEPLOY.md](./DEPLOY.md) | Cloud deploy (Fly/Railway + Vercel) + LAN / Cloudflare Tunnel |
| [SECURITY.md](./SECURITY.md) | Hardening for a public deploy |
| [docs/media/github-social-preview.png](./docs/media/github-social-preview.png) | GitHub Social Preview (1280×640) — upload under **Settings → Social preview** |
| [DeepWiki](https://deepwiki.com/shubhamsinha1010/CricLot) | Auto-generated architecture wiki (refresh after big pushes) |

---

## What’s intentionally later

RTM / trades, licensed live score feeds, Excel import, payments, multi-sport — see [PRODUCT.md](./PRODUCT.md). Catalog + auction path (including unsold re-auction) works without third-party score APIs.

---

## License

[MIT](./LICENSE) © 2026 [shubhamsinha1010](https://github.com/shubhamsinha1010)
