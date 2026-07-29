# CricLot

**Live cricket player auctions for private leagues** — create a room, share a code, bid in real time, and leave with full squads.

Built as a playable product (not a demo CRUD app): multi-role consoles, a server-authoritative auction engine, and WebSocket fan-out so every client stays in sync.

Inspired by IPL-style / [CricBattle Auction House](https://m.cricbattle.com/AuctionHouse) flows.

---

## Why this project

Friend-league auctions usually die in spreadsheets: timers drift, budgets go wrong, and half the room refreshes the wrong tab.

CricLot keeps **one server as the source of truth** for the current player, hold timer, bids, purses, and squads — so host, owners, and a display board stay aligned without refresh hacks.

---

## Highlights (engineering)

| Area | What you’ll find in the code |
|---|---|
| **Realtime auction engine** | Lot lifecycle (`pending` → `live` → `paused` → `completed`), hold timer that resets on bid, sold/unsold reveal beat |
| **Concurrency-safe bidding** | Server validates purse, increment, squad cap, and “already leading”; persists every bid |
| **Multi-screen UX** | Host console, team console (live bid feed + outbid cue), TV/display board, scoreboard |
| **Rooms & auth** | JWT accounts, room codes, lobby prep (player pool browse, kick team, invite link), session seats |
| **Catalog-first setup** | Curated league JSON → import full player pool → auction (no paid API required for MVP) |
| **Architecture** | FastAPI layered (`api` → `services` → `repositories` → `models`); Next.js App Router feature modules |
| **Ops for real play** | Game-night deploy path (Caddy + Cloudflare Tunnel) documented in [DEPLOY.md](./DEPLOY.md) |

Money is stored as **integer Lakhs** (no floats).

---

## Product loop

1. Sign up / log in  
2. Create a room from a league catalog (or join with a code)  
3. Friends claim team names in the lobby  
4. Host starts the auction  
5. Players come up one-by-one; teams bid live  
6. Sold / unsold → next lot → pool exhausted  
7. Review squads + auction scoreboard  

More product detail: [PRODUCT.md](./PRODUCT.md)

---

## Tech stack

| Layer | Choice |
|---|---|
| Backend | **Python 3.12+**, **FastAPI**, SQLAlchemy 2.x (async) |
| DB | **SQLite** (+ aiosqlite) for local / friend-group MVP |
| Realtime | In-process **WebSocket** hub (auction room fan-out) |
| Auth | JWT (users) · optional host/team keys for auction actions |
| Frontend | **Next.js 15** (App Router), TypeScript, Tailwind CSS |
| Proxy / share | Caddy + Cloudflare Tunnel (see deploy docs) |

```text
Browser (host / team / display)
        │  REST + WebSocket
        ▼
   FastAPI  ── AuctionEngine ── SQLite
        │
   WS hub fan-out (live state snapshots)
```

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

Friend-group / tunnel hosting: **[DEPLOY.md](./DEPLOY.md)**

---

## Screenshots

> *Tip for reviewers:* drop 2–3 GIFs or screenshots here later (lobby → live bid → sold beat). Visuals help more than another paragraph of text.

| Lobby | Team console | Display board |
|---|---|---|
| _add image_ | _add image_ | _add image_ |

---

## What’s intentionally later

Unsold re-auction rounds, RTM/trades, licensed live score feeds, Excel import, payments — see roadmap in [PRODUCT.md](./PRODUCT.md). Catalog + auction path works without third-party score APIs.

---

## License

[MIT](./LICENSE) © 2026 [shubhamsinha1010](https://github.com/shubhamsinha1010)
