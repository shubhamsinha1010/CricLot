"""WebSocket fan-out load test for a RUNNING CricLot server.

Bootstraps its own tournament over the REST API, opens one WebSocket per team, then
hammers the bid endpoint and measures how long each `bid_placed` broadcast takes to
reach every socket.

Latency is measured from the moment a bid request leaves the client to the moment the
resulting `bid_placed` frame lands on each socket. The engine broadcasts before the HTTP
response is returned, so an ack-relative measurement would be negative by design.

Notes:
* Needs `httpx` and `websockets` — both already installed via `fastapi[standard]` /
  `uvicorn[standard]`.
* Run the server with `DEBUG=false`. Debug mode echoes every statement to stdout,
  which alone pushes bid p95 from ~1s to ~4s and makes the numbers meaningless.
* The server rate-limits per client IP (bids, room creation, WS connects). Every team
  gets its own synthetic `X-Forwarded-For` address so the limiter buckets per team
  instead of throttling the whole run. Point this at your own server only.

Run:

    cd backend
    .venv/bin/uvicorn app.main:app --port 8099 &
    .venv/bin/python scripts/ws_load_test.py --base-url http://127.0.0.1:8099 --teams 50
    .venv/bin/python scripts/ws_load_test.py --base-url http://127.0.0.1:8099 \\
        --teams 50 --rounds 10 --max-p95-ms 750

Reuse an already-seeded auction instead of creating one:

    .venv/bin/python scripts/ws_load_test.py --auction-id 3 --host-key <key>
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import sys
import time
from collections import Counter
from dataclasses import dataclass, field

import httpx
import websockets
from websockets.asyncio.client import ClientConnection

HOLD_SECONDS = 300
BID_INCREMENT = 1
BASE_PRICE = 1
TEAM_BUDGET = 1_000_000
MAX_SQUAD_SIZE = 50


def team_ip(index: int) -> str:
    """Synthetic per-team client IP so per-IP rate limits do not mask latency."""
    return f"10.{index // 65024 % 256}.{index // 254 % 256}.{index % 254 + 1}"


@dataclass
class Team:
    index: int
    id: int
    access_key: str

    @property
    def headers(self) -> dict[str, str]:
        return {"X-Team-Key": self.access_key, "X-Forwarded-For": team_ip(self.index)}


@dataclass
class Socket:
    index: int
    connection: ClientConnection
    # price -> monotonic time the bid_placed frame arrived
    arrivals: dict[int, float] = field(default_factory=dict)
    frames: int = 0
    error: str | None = None


@dataclass
class Report:
    teams: int
    connections: int
    dropped: list[str]
    bids_attempted: int
    bids_accepted: int
    rejections: Counter[str]
    frames_received: int
    latencies_ms: list[float]
    fanout_spread_ms: list[float]
    wall_seconds: float

    def percentile(self, pct: float, samples: list[float] | None = None) -> float:
        values = self.latencies_ms if samples is None else samples
        if not values:
            return float("nan")
        ordered = sorted(values)
        rank = min(len(ordered) - 1, int(round(pct / 100 * (len(ordered) - 1))))
        return ordered[rank]

    def render(self) -> str:
        lines = [
            "=" * 62,
            "CricLot WebSocket load test",
            "=" * 62,
            f"teams / connections established : {self.teams} / {self.connections}",
            f"connections dropped            : {len(self.dropped)}",
            f"bids attempted                 : {self.bids_attempted}",
            f"bids accepted                  : {self.bids_accepted}",
            f"bids rejected                  : {sum(self.rejections.values())}",
        ]
        for reason, count in self.rejections.most_common():
            lines.append(f"    - {reason:<24} : {count}")
        lines += [
            f"broadcast frames received      : {self.frames_received}",
            f"fan-out samples (bid->frame)   : {len(self.latencies_ms)}",
            f"latency p50 / p95 / p99 (ms)   : "
            f"{self.percentile(50):.1f} / {self.percentile(95):.1f} / {self.percentile(99):.1f}",
            f"latency mean / max (ms)        : "
            f"{statistics.fmean(self.latencies_ms) if self.latencies_ms else float('nan'):.1f}"
            f" / {max(self.latencies_ms, default=float('nan')):.1f}",
            f"hub spread first->last socket  : "
            f"p50 {self.percentile(50, self.fanout_spread_ms):.1f}ms / "
            f"p95 {self.percentile(95, self.fanout_spread_ms):.1f}ms",
            f"total wall time (s)            : {self.wall_seconds:.2f}",
        ]
        for detail in self.dropped:
            lines.append(f"DROPPED: {detail}")
        return "\n".join(lines)


def classify(status: int, detail: str) -> str:
    lowered = detail.lower()
    if status == 429:
        return "rate limited"
    if status == 403:
        return "forbidden"
    if "already the leading bidder" in lowered:
        return "already leading"
    if "minimum bid" in lowered:
        return "lost the race (increment)"
    if "remaining squad" in lowered or "budget" in lowered:
        return "purse rules"
    if "squad is full" in lowered:
        return "squad full"
    if "no open lot" in lowered or "not live" in lowered:
        return "lot closed"
    return f"other ({status}: {detail[:40]})"


async def bootstrap(http: httpx.AsyncClient, team_count: int) -> tuple[int, str, list[Team]]:
    response = await http.post(
        "/api/v1/tournaments",
        json={
            "name": f"Load Test {int(time.time())}",
            "hold_seconds": HOLD_SECONDS,
            "bid_increment": BID_INCREMENT,
            "default_base_price": BASE_PRICE,
            "default_budget": TEAM_BUDGET,
            "max_squad_size": MAX_SQUAD_SIZE,
        },
        headers={"X-Forwarded-For": team_ip(0)},
    )
    response.raise_for_status()
    tournament = response.json()
    host_key = tournament["host_key"]
    host_headers = {"X-Host-Key": host_key}

    teams: list[Team] = []
    for index in range(team_count):
        created = await http.post(
            f"/api/v1/tournaments/{tournament['id']}/teams",
            json={"name": f"Load Team {index}", "short_code": f"L{index:03d}"},
            headers={**host_headers, "X-Forwarded-For": team_ip(index)},
        )
        created.raise_for_status()
        body = created.json()
        teams.append(Team(index=index, id=body["id"], access_key=body["access_key"]))

    players = await http.post(
        f"/api/v1/tournaments/{tournament['id']}/players",
        json={
            "players": [
                {
                    "name": f"Load Player {i}",
                    "role": "bat",
                    "base_price": BASE_PRICE,
                    "sort_order": i,
                }
                for i in range(1, max(2, team_count) + 1)
            ]
        },
        headers={**host_headers, "X-Forwarded-For": team_ip(0)},
    )
    players.raise_for_status()

    auction = await http.post(
        f"/api/v1/tournaments/{tournament['id']}/auction",
        headers={**host_headers, "X-Forwarded-For": team_ip(0)},
    )
    auction.raise_for_status()
    auction_id = auction.json()["id"]

    started = await http.post(
        f"/api/v1/auctions/{auction_id}/start",
        headers={**host_headers, "X-Forwarded-For": team_ip(0)},
    )
    started.raise_for_status()
    return auction_id, host_key, teams


async def fetch_teams(http: httpx.AsyncClient, auction_id: int, host_key: str) -> list[Team]:
    state = await http.get(f"/api/v1/auctions/{auction_id}")
    state.raise_for_status()
    tournament_id = state.json()["tournament_id"]
    detail = await http.get(
        f"/api/v1/tournaments/{tournament_id}", headers={"X-Host-Key": host_key}
    )
    detail.raise_for_status()
    teams = []
    for index, team in enumerate(detail.json()["teams"]):
        if not team.get("access_key"):
            raise SystemExit("Host key did not unlock team access keys")
        teams.append(Team(index=index, id=team["id"], access_key=team["access_key"]))
    if not teams:
        raise SystemExit("Auction has no teams to bid with")
    return teams


async def reader(socket: Socket) -> None:
    try:
        async for raw in socket.connection:
            socket.frames += 1
            frame = json.loads(raw)
            if frame.get("event") != "bid_placed":
                continue
            price = frame["patch"]["current_lot"]["current_price"]
            socket.arrivals.setdefault(int(price), time.monotonic())
    except websockets.exceptions.ConnectionClosed as exc:
        socket.error = f"socket {socket.index} closed: {exc}"
    except asyncio.CancelledError:
        raise


async def open_sockets(ws_url: str, count: int) -> tuple[list[Socket], list[str]]:
    sockets: list[Socket] = []
    failures: list[str] = []
    for index in range(count):
        try:
            connection = await websockets.connect(
                ws_url,
                additional_headers={"X-Forwarded-For": team_ip(index)},
                open_timeout=10,
                max_queue=None,
            )
        except (OSError, websockets.exceptions.WebSocketException) as exc:
            failures.append(f"socket {index} failed to connect: {exc}")
            continue
        sockets.append(Socket(index=index, connection=connection))
    return sockets, failures


async def run(args: argparse.Namespace) -> Report:
    started_wall = time.monotonic()
    limits = httpx.Limits(max_connections=args.teams + 8)
    async with httpx.AsyncClient(
        base_url=args.base_url, timeout=20.0, limits=limits
    ) as http:
        if args.auction_id:
            if not args.host_key:
                raise SystemExit("--auction-id requires --host-key")
            auction_id = args.auction_id
            teams = await fetch_teams(http, auction_id, args.host_key)
        else:
            auction_id, _, teams = await bootstrap(http, args.teams)
        teams = teams[: args.teams]

        ws_url = (
            args.base_url.replace("https://", "wss://").replace("http://", "ws://")
            + f"/api/v1/ws/auctions/{auction_id}"
        )
        sockets, drops = await open_sockets(ws_url, len(teams))
        readers = [asyncio.create_task(reader(socket)) for socket in sockets]

        # Let every socket receive its snapshot before the bid storm starts.
        await asyncio.sleep(1.0)

        state = (await http.get(f"/api/v1/auctions/{auction_id}")).json()
        price = int(state["current_lot"]["current_price"])

        attempted = 0
        rejections: Counter[str] = Counter()
        # accepted price -> monotonic time the bid request left the client
        acks: dict[int, float] = {}

        # Bids serialize on the per-auction lock; cap in-flight requests so the reported
        # latency reflects fan-out rather than queueing behind 50 simultaneous bids.
        gate = asyncio.Semaphore(args.concurrency)

        async def bid(team: Team, amount: int) -> None:
            nonlocal attempted
            attempted += 1
            async with gate:
                sent = time.monotonic()
                response = await http.post(
                    f"/api/v1/auctions/{auction_id}/bids",
                    json={"amount": amount},
                    headers=team.headers,
                )
            if response.status_code == 200:
                acks[int(response.json()["current_lot"]["current_price"])] = sent
                return
            detail = ""
            if response.headers.get("content-type", "").startswith("application/json"):
                detail = str(response.json().get("detail", ""))
            rejections[classify(response.status_code, detail)] += 1

        for round_index in range(args.rounds):
            offset = price + round_index * len(teams)
            await asyncio.gather(
                *(
                    bid(team, offset + position + 1)
                    for position, team in enumerate(teams)
                )
            )

        # Drain in-flight broadcasts.
        await asyncio.sleep(args.drain_seconds)

        for task in readers:
            task.cancel()
        await asyncio.gather(*readers, return_exceptions=True)

        latencies: list[float] = []
        arrivals_by_price: dict[int, list[float]] = {price: [] for price in acks}
        frames = 0
        for socket in sockets:
            frames += socket.frames
            if socket.error:
                drops.append(socket.error)
            for accepted_price, sent in acks.items():
                arrival = socket.arrivals.get(accepted_price)
                if arrival is not None:
                    latencies.append((arrival - sent) * 1000)
                    arrivals_by_price[accepted_price].append(arrival)
            await socket.connection.close()

        spread = [
            (max(times) - min(times)) * 1000
            for times in arrivals_by_price.values()
            if len(times) > 1
        ]

    return Report(
        teams=len(teams),
        connections=len(sockets),
        dropped=drops,
        bids_attempted=attempted,
        bids_accepted=len(acks),
        rejections=rejections,
        frames_received=frames,
        latencies_ms=latencies,
        fanout_spread_ms=spread,
        wall_seconds=time.monotonic() - started_wall,
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--teams", type=int, default=50)
    parser.add_argument("--rounds", type=int, default=5)
    parser.add_argument(
        "--auction-id",
        type=int,
        default=0,
        help="Reuse an existing live auction instead of bootstrapping one",
    )
    parser.add_argument("--host-key", default="", help="Required with --auction-id")
    parser.add_argument(
        "--concurrency",
        type=int,
        default=4,
        help="Max in-flight bid requests (raise to stress the per-auction lock)",
    )
    parser.add_argument("--max-p95-ms", type=float, default=1000.0)
    parser.add_argument("--drain-seconds", type=float, default=1.5)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.teams < 1:
        raise SystemExit("--teams must be >= 1")
    report = asyncio.run(run(args))
    print(report.render())

    if report.connections < report.teams:
        print(f"FAIL: only {report.connections}/{report.teams} connections established")
        return 1
    if report.dropped:
        print(f"FAIL: {len(report.dropped)} connection(s) dropped")
        return 1
    if not report.latencies_ms:
        print("FAIL: no broadcast latency samples collected")
        return 1
    p95 = report.percentile(95)
    if p95 > args.max_p95_ms:
        print(f"FAIL: p95 {p95:.1f}ms exceeds --max-p95-ms {args.max_p95_ms:.1f}ms")
        return 1
    print(f"PASS: p95 {p95:.1f}ms within {args.max_p95_ms:.1f}ms")
    return 0


if __name__ == "__main__":
    sys.exit(main())
