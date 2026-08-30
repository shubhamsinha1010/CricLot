# 2-minute demo script

For a recruiter walkthrough, a screen recording, or a live call. The point is
to show a **server-authoritative realtime system**, not a CRUD app, so every
beat below is about multiple screens agreeing with each other.

---

## Before you hit record (5 minutes)

```bash
./deploy/game-night.sh          # or: uvicorn app.main:app --port 8000 + npm run dev
```

Open four browser windows/tabs, sized so at least three are visible at once:

| Window | URL | Who |
|---|---|---|
| 1 | `/auctions/{id}/host` | you, the host |
| 2 | `/auctions/{id}/team` | team A (log in or use its team link) |
| 3 | `/auctions/{id}/team` | team B (separate profile / incognito) |
| 4 | `/auctions/{id}/display` | the TV board |

Pre-seed so you never type during the demo: create a room from the catalog,
let both teams claim names, and stop **just before** starting the auction. Set
hold time to 30s and give each team a purse that runs out inside a few lots —
a visible "cannot afford this" moment is worth more than a long pool.

---

## The script

**0:00 — What it is (15s)**
> "CricLot runs IPL-style player auctions for private leagues. A host, any
> number of team owners, and a display board — all driven by one server that
> owns the clock, the purses, and the current player."

Show window 4 (display board) with the lobby state.

**0:15 — Start the auction (15s)**

Click **Start** in window 1. Point out that the first player, the price, and
the countdown appear on the team consoles and the display board at the same
time, with no refresh.

> "Nothing here is polling. The server opened the lot, armed a 30-second hold
> timer, and pushed one state snapshot to every subscriber."

**0:30 — Bid war (30s)**

Bid from window 2, then window 3, then 2 again. Narrate while clicking:

> "Each bid is validated server-side — purse, minimum increment, squad cap, and
> you can't outbid yourself. Watch the countdown: every accepted bid resets the
> hold timer, so a late bid extends the lot. That's the rule real auctions use,
> and the server enforces it, not the browser."

Let the timer run down to ~5s once so the reset is visually obvious when you
bid again.

**1:00 — Sold beat (15s)**

Let the timer expire (or hit **force settle**).

> "Timer expiry settles the lot with no host action: purse deducted, player
> assigned, sold card on all three screens, then the next player opens."

**1:15 — Purse pressure (20s)**

Bid up to a team's limit and try to go higher from the poorer team.

> "Bids are blocked once a team can't cover the raise *and* still afford base
> price for its remaining slots. The bid button knows its own ceiling because
> the server ships each team's max bid with every update."

**1:35 — Resilience (15s)**

Reload one team window mid-lot, or kill the tab and reopen.

> "State lives on the server, so a refresh rejoins the same lot with the same
> countdown. Same reason a server restart re-arms the timers instead of
> freezing the auction."

**1:50 — Close (10s)**

Open `/auctions/{id}/scoreboard`.

> "At the end: final squads, spend per team, and the unsold list — which the
> host can re-auction in a second round."

---

## If someone asks "how does it work?"

- Architecture, bid sequence diagram, timer design, role matrix:
  [docs/ARCHITECTURE.md](./ARCHITECTURE.md)
- The whole flow is pinned by tests: `cd backend && pytest`
- Fan-out under load: `python backend/scripts/ws_load_test.py --teams 50`

## Recording tips

- Record all windows in one frame — the demo *is* the synchronization.
- Zoom the browser to ~110%; countdowns and purses must be readable.
- Keep it under 2:00. Cut the lobby setup, start at "Start auction".
