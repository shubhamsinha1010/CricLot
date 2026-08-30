# CricLot architecture

How a bid becomes state, who is allowed to do what, and what the deployment
topology has to guarantee. Product scope lives in [PRODUCT.md](../PRODUCT.md);
hosting commands live in [DEPLOY.md](../DEPLOY.md).

---

## 1. Components

```mermaid
flowchart TB
  subgraph clients [Browsers]
    H[Host console<br/>/auctions/id/host]
    T[Team consoles<br/>/auctions/id/team]
    D[Display + scoreboard<br/>read-only]
  end

  subgraph fe [frontend/ — Next.js 15]
    Pages[App Router pages]
    Gates[Host/Team gates]
    Hook[useAuctionRoom<br/>WS + REST fallback]
    Client[apiRequest client]
  end

  subgraph be [backend/ — FastAPI]
    Routers[api/v1 routers]
    Engine[AuctionEngine<br/>state machine]
    Runtime[Timer runtime<br/>per auction]
    Hub[AuctionHub<br/>WS fan-out]
    Repos[Repositories]
    DB[(SQLite / Postgres)]
  end

  H & T & D --> Pages --> Gates --> Hook
  Hook -->|control + bids| Client --> Routers
  Hook -->|subscribe| Hub
  Routers --> Engine
  Engine --> Repos --> DB
  Engine --> Runtime
  Runtime -->|deadline expiry| Engine
  Engine -->|broadcast| Hub --> Hook
```

The server is the only clock. Clients never decide when a lot closes; they
render `AuctionState` and count down against `server_time`.

---

## 2. Bid path (happy case)

```mermaid
sequenceDiagram
  participant TeamB as Team B browser
  participant API as POST /auctions/{id}/bids
  participant Eng as AuctionEngine
  participant RT as Timer runtime
  participant Hub as AuctionHub
  participant Others as All subscribers

  TeamB->>API: bid (X-Team-Key or JWT)
  API->>Eng: place_bid(auction, team, amount)
  Eng->>Eng: acquire per-auction lock
  Eng->>Eng: validate purse, increment, squad cap, not already leading
  Eng->>Eng: persist Bid + update lot price/leader
  Eng->>RT: re-arm hold timer (30s from now)
  Eng->>Hub: broadcast bid_placed patch
  Hub-->>Others: slim patch (price, leader, team caps)
  API-->>TeamB: 200 AuctionState
```

Two properties this buys:

- **Bid races are serialized.** Every engine mutation runs inside the
  per-auction `asyncio.Lock` from the runtime registry, so two simultaneous
  bids cannot both read the same current price.
- **`bid_placed` is a patch, not a snapshot.** The hot path ships price,
  leader, and per-team bid caps instead of the full state, which keeps fan-out
  cheap when 50 sockets are attached to one lot.

---

## 3. Timers

Three deadlines per auction, all stored as absolute timestamps on the row and
mirrored by an in-process task:

| Timer | Armed when | Effect on expiry |
|---|---|---|
| **Hold** (`hold_seconds`, default 30s) | Lot opens, re-armed on every accepted bid | Settle lot: sold to leader, or unsold |
| **Reveal** (`lot_reveal_seconds`, ~3s) | Lot settles | Keep the sold/unsold card on screen, then open the next lot |
| **Team pause** (`pause_duration_seconds`) | A team spends one of its pauses | Auto-resume the auction |

Each task sleeps to its absolute deadline and re-checks that the deadline it
was armed for is still the current one before acting, so a stale task after a
bid or a host override is a no-op instead of an early settle.

Two safety nets for the case where the process was not running when a deadline
passed:

- `restore_timers()` on startup re-arms tasks for live auctions.
- `_catch_up_expired_locked` settles overdue lots on any read, so a client that
  polls after a restart gets the correct state rather than a frozen lot.

---

## 4. Roles and authorization

Three roles, resolved server-side. `GET /api/v1/auctions/{id}/seat` tells a
client which one it is holding so the UI can pick a console without leaking
keys into URLs.

| Role | Proof | Can do |
|---|---|---|
| **Host** | Tournament owner JWT, or `X-Host-Key` | start, pause/resume as host, force settle, nominate, skip, reorder queue, re-auction unsold |
| **Team** | Team owner JWT, or `X-Team-Key` | place bids, spend a team pause, read own purse and squad |
| **Display** | Nothing | read `AuctionState` over REST/WS, subscribe to the room |

```mermaid
flowchart LR
  Req[Request] --> J{JWT owns tournament<br/>or X-Host-Key matches?}
  J -->|yes| Host[role = host]
  J -->|no| K{JWT owns a team here<br/>or X-Team-Key matches?}
  K -->|yes| Team[role = team]
  K -->|no| Display[role = display — read only]
```

Host-only routes call `TournamentService.assert_host_access` and return 403 for
team keys and anonymous callers. Team routes resolve the team through
`resolve_team_for_tournament`, which rejects a key belonging to a different
tournament. The role matrix is pinned by tests in
`backend/tests/test_e2e_auction.py`.

Public surface hardening (rate limits, security headers, boot-time refusal to
run with the default `JWT_SECRET` when `DEBUG=false`) is described in
[SECURITY.md](../SECURITY.md).

---

## 5. Deployment topology

```mermaid
flowchart LR
  Users[Browsers] --> Vercel[Vercel<br/>Next.js frontend]
  Users -->|WSS + REST| Api[Fly.io / Railway<br/>FastAPI, single instance]
  Vercel -->|NEXT_PUBLIC_API_BASE_URL| Api
  Api --> Pg[(Postgres)]
```

**The API must run as a single instance with a single worker.** The WebSocket
hub and the timer runtime are in-process: a second worker would own a separate
room registry and a separate set of timers, so half the clients would miss
broadcasts and a lot could be settled twice. Horizontal scale needs a Redis
pub/sub hub plus a shared timer coordinator first — that is deliberately out of
scope (see [PRODUCT.md](../PRODUCT.md)).

Practically this means: one Fly machine with `auto_stop_machines = false` and
`min_machines_running = 1` (timers must stay warm), or one Railway replica.

---

## 6. Testing and load

| Suite | Command | Covers |
|---|---|---|
| Backend unit + E2E | `cd backend && pytest` | full host flow, multi-client WS broadcast, timer reset and auto-settle, purse/increment/squad validation, role matrix, chat, imports, catalog |
| WebSocket load | `python backend/scripts/ws_load_test.py --teams 50` | 50+ concurrent bidders against a running server; reports fan-out latency percentiles and fails on dropped connections |

CI runs the backend suite and a frontend lint + build on every push and PR.

Baseline from a laptop run (50 sockets, 250 bids, SQLite, `DEBUG=false`): every
socket stayed connected, and the hub delivered each `bid_placed` frame to all 50
subscribers within **~5ms p50 / 16ms p95** of the first delivery. End-to-end
bid-to-frame latency (p50 261ms, p95 962ms) is dominated by bids queueing on the
per-auction lock — that serialization is the correctness guarantee, and it is
also the thing to attack first if a room ever needs to be faster.
