# CricLot

**CricLot** is a web app for running **live cricket player auctions** for private leagues — friends, corporates, and local tournaments. Create a room from a league catalog, share a code, bid in real time, and leave with full squads and a shared scoreboard.

Inspired by IPL-style / [CricBattle Auction House](https://m.cricbattle.com/AuctionHouse) flows, focused first on a playable auction experience.

---

## What problem it solves

Fantasy and private leagues often start with a chaotic spreadsheet auction: timers drift, budgets go wrong, and half the room refreshes the wrong tab.

CricLot keeps **one server as the source of truth** for the current player, timer, bids, purses, and squads — so every owner and the host stay in sync without refresh hacks.

---

## Who it’s for

| Role | What they do |
|---|---|
| **Host** | Creates the room from a league, starts/pauses the auction, force-settles stuck lots |
| **Team owner** | Joins with a team name, bids from their purse, uses limited pauses, builds a squad |
| **Spectator / display** | Optional read-only live board for a TV or second screen |

---

## Core product loop

1. Sign up / log in  
2. Create an auction room from a **league catalog** (or join with a room code)  
3. Friends join and pick team names  
4. Host starts the auction  
5. Players come up **one by one**; teams bid live  
6. Sold / unsold → next lot → until the pool is done  
7. Everyone reviews **squads** and the **auction scoreboard**

---

## Features

### Accounts & rooms

- User signup / login (JWT session)
- **Password recovery** — one-time recovery code (shown once, 30 min expiry; no email in MVP) → set new password and sign in
- **Create room** from a curated competition catalog
- **Import CSV / Excel** custom player lists into a new room (`/create/custom`)
- **Join with room code** + team name
- **My rooms** — return to lobbies you host or joined
- Shareable lobby with copyable room code

### League catalog

- Local curated tournaments and player pools (no third-party API required for auction setup)
- Includes competitions such as **The Hundred Men/Women 2026**, plus other seeded leagues
- Import a full player pool into a new auction room in one step
- Player metadata: role, franchise/squad name, nationality, base price
- Custom lists: CSV/XLSX columns `name, role, base_price, squad_name, nationality, sort_order` (name required)

### Live auction engine

- Auction states: `pending` → `live` → `paused` → `completed`
- Players nominated one lot at a time with a **hold timer** (default 30s; resets on new bid)
- Bid validation: purse, increment steps, squad capacity, “already leading” rules
- Default room economics (Lakhs): **200L** purse, **1L** base, **+1 / +5 / +10L** raises, **max 13** squad
- **Player order** chosen at room create:
  - **Random** — full shuffle
  - **By role** — host-ordered preference (e.g. Batter → All-rounder → WK → Bowler), shuffled within each role
- Persist every bid; broadcast auction state over **WebSocket**

### Host console

- Start auction when ≥2 teams have joined
- **Host pause** — freezes the lot clock until the host resumes (no auto-resume)
- Force sell / unsold when a lot is stuck
- **Nominate / skip / reorder** — pick who comes next, skip one queued player (or **Skip all**) as unsold, or reshuffle the upcoming queue (before start and mid-auction)
- Live overview of current player, price, timer, recent bids, and squads

### Team console

- Sticky purse / squad / pause remaining
- Large “on the block” player stage (role, squad, nationality)
- One-tap bid rail (min / +5L / +10L) plus optional custom amount
- Team pauses (limited uses) with auto-resume after a short hold
- Live squad panel for all teams

### Display board

- Read-only live view for a shared screen: current lot, timer, bids, squads
- **Live reactions** — spectators (and teams) tap emoji; they float across every connected board (ephemeral, no history)

### Auction scoreboard

- Post- and mid-auction **standings** from squads bought
- Ranked teams with spend, purse left, role mix, and full bought lists
- **Sold list** — player, buyer team, price
- **Unsold list** — players with no bids (base price shown)
- **Export** — download **CSV** (sold + squads + unsolds) or **PDF** (print / Save as PDF)
- Host can start an **unsold re-auction round** after the first pass completes (repeatable while unsolds remain)
- Ready to extend later with **match fantasy points**

### The Hundred fixtures hub

- Navbar **Fixtures** for **The Hundred Men 2026**
- Tabs:
  - **Live** — current match window or up-next + recently played
  - **Schedule** — full curated men’s fixtures (dates, venues, matchups)
  - **Squads** — franchise cards
- Tap a team name → slide-over list of catalog players for that franchise

### UX / product polish

- Brand: **CricLot** (pitch-green visual language)
- Public SEO: metadata, Open Graph image, sitemap/robots, Organization schema, and a how-to/FAQ guide for live cricket auction searches
- Site-wide navbar: Fixtures, Leagues, Join, My rooms, auth
- Live connection / auction status chips without duplicate “Live” labels
- **Disconnect banner** — clear “You’re disconnected” alert with retry (not just a chip); brief “Back online” when restored; bidding blocked while offline
- **Live reactions** on display / team / host boards during the auction
- Clear empty states (e.g. auction complete vs waiting for next lot)
- **Sold cue** — strong fullscreen SOLD stamp + optional sound (mute toggle on host/display/team); softer cue for unsold
- **Voice chat** — header **Mic / Mic off / Mic on** on lobby + auction boards. Peer-to-peer WebRTC (signaling over the auction WebSocket, free Google STUN). No paid SFU. Starts muted; Leave hangs up. Strict NATs may fail for some friends (try phone hotspot).
- **Room chat** — group text chat on host / team / display boards over the auction WebSocket (ephemeral recent history; emoji insert in the composer)

---

## Default auction rules (MVP)

| Setting | Default |
|---|---|
| Team budget | 200 Lakhs |
| Base price | 1L |
| Bid raises | +1L / +5L / +10L |
| Hold / bid timer | 30 seconds (resets on bid) |
| Purse reserve | Keep `default_base_price` × remaining empty slots after this buy |
| Max squad size | 13 |
| Auction end | Pool exhausted **or** every team has a full squad (leftover queued → unsold) |
| Team pauses | 5 per team (timed auto-resume) |
| Host pause | Indefinite until host resumes |
| Player order | Random **or** by role preference |

Money is stored and shown as **integer Lakhs** (never floats).

---

## What’s next (planned)

These are intentional follow-ons, not missing MVP auction pieces:

- **Fantasy / match points** using CricBattle-style scoring (manual scorecard import first, live feed later)
- Richer public tournament pages
- RTM, trades
- Payments, multi-sport, email delivery for password reset

---

## Tech stack

### Overview

```
frontend/     Next.js (App Router) + TypeScript + Tailwind CSS
backend/      FastAPI + Python 3.12+
database/     SQLite (local MVP) → PostgreSQL (production)
realtime/     WebSockets (auction room fan-out)
```

### Backend

| Layer | Choice |
|---|---|
| API framework | **FastAPI** |
| Language | **Python 3.12+** |
| ORM | **SQLAlchemy 2.x** |
| Local DB | **SQLite** via **aiosqlite** (`DATABASE_URL`) |
| Production DB | **PostgreSQL** (async) |
| Auth | JWT for users; `X-Host-Key` / `X-Team-Key` for auction actions |
| Realtime | In-process WebSocket hub + auction timer runtime |
| Catalog | Local JSON store (`tournaments.json`, fixtures JSON) |
| Optional feed | Entity Sport client stub (future live scores) |

Architecture style: thin routers → services (rules) → repositories (SQL) → models.  
Auction lifecycle is a small **state machine**; bids are concurrency-safe on the server.

### Frontend

| Layer | Choice |
|---|---|
| Framework | **Next.js App Router** |
| Language | **TypeScript** |
| Styling | **Tailwind CSS** |
| Structure | `app/` routes + `features/` (auction, rooms, catalog, fixtures, auth) |
| Live UI | WebSocket subscription to auction state; server remains source of truth |
| Voice | WebRTC mesh; auction WS for signaling only (media peer-to-peer) |

### Repo layout

```
cric-auction/
├── backend/                 # FastAPI application
│   └── app/
│       ├── api/v1/          # HTTP + WebSocket routes
│       ├── services/        # Auction engine, rooms, catalog
│       ├── repositories/    # Persistence
│       ├── models/          # SQLAlchemy models
│       ├── schemas/         # Pydantic DTOs
│       ├── realtime/        # WS hub + timers
│       └── data/catalog/    # Curated leagues + fixtures
└── frontend/                # Next.js application
    └── src/
        ├── app/             # Routes only
        ├── features/        # Domain UI + API clients
        └── shared/          # Brand, UI primitives, format helpers
```

### Realtime contract

- Server owns **timer**, **current lot**, and **validated bids**
- Clients subscribe to `/api/v1/ws/auctions/{id}`
- Bid / pause / resume / settle go through HTTP; results fan out on the socket

### Explicit non-goals (for now)

- Microservices  
- GraphQL  
- Native mobile apps  
- Redis-required multi-worker auction (single process is fine for MVP)

---

## How to run (local)

```bash
# Backend
cd backend
.venv/bin/uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend
npm run dev   # http://localhost:3000
```

---

## Summary

**CricLot** turns a private cricket auction into a shared live product: catalog → room → real-time bidding → squads → standings, with The Hundred fixtures alongside. It’s built as a focused **FastAPI + Next.js** app with a server-authoritative auction engine — ready to grow into match scoring without rewriting the auction core.
