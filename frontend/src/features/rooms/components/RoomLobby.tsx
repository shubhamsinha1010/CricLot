"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  useCallback,
  useEffect,
  useState,
  useTransition,
  type FormEvent,
} from "react";

import { LeagueTheme } from "@/features/auction/components/LeagueTheme";
import { themeFromNotesAndName } from "@/features/auction/lib/leagueTheme";
import { useAuthUser } from "@/features/auth/components/AuthPanel";
import { LobbyLiveSync } from "@/features/rooms/components/LobbyLiveSync";
import { LobbyPlayerPool } from "@/features/rooms/components/LobbyPlayerPool";
import {
  getRoom,
  joinRoom,
  removeRoomTeam,
  type Room,
} from "@/features/rooms/api";
import { startAuction } from "@/features/tournament/api";
import { ApiError } from "@/lib/api/client";
import { formatRoleOrder } from "@/shared/lib/format";
import { Button } from "@/shared/ui/Button";
import { Field } from "@/shared/ui/Field";
import { Input } from "@/shared/ui/Input";

const STATUS_LABEL: Record<string, string> = {
  pending: "Waiting to start",
  live: "Live now",
  paused: "Paused",
  completed: "Finished",
};

export function RoomLobby({ roomCode }: { roomCode: string }) {
  const router = useRouter();
  const { user, ready } = useAuthUser();
  const [room, setRoom] = useState<Room | null>(null);
  const [teamName, setTeamName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [copied, setCopied] = useState<"code" | "link" | null>(null);
  const [pending, startTransition] = useTransition();

  const refresh = useCallback(() => {
    return getRoom(roomCode).then(setRoom);
  }, [roomCode]);

  const softRefresh = useCallback(() => {
    void refresh().catch(() => undefined);
  }, [refresh]);

  useEffect(() => {
    if (!ready) return;
    if (!user) {
      router.replace(`/login?next=/rooms/${roomCode}`);
      return;
    }
    void refresh().catch((err) =>
      setError(err instanceof ApiError ? err.message : "Failed to load room"),
    );
  }, [roomCode, user, ready, router, refresh]);

  function onJoin(event: FormEvent) {
    event.preventDefault();
    startTransition(async () => {
      try {
        const next = await joinRoom(roomCode, teamName);
        setRoom(next);
        setError(null);
        setMessage(null);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Could not join");
      }
    });
  }

  function onStartAuction() {
    if (!room) return;
    startTransition(async () => {
      try {
        await startAuction(room.auction_id);
        await refresh();
        setMessage("Auction is live — open your team console to bid");
        setError(null);
      } catch (err) {
        setError(
          err instanceof ApiError ? err.message : "Could not start auction",
        );
      }
    });
  }

  function onRemoveTeam(teamId: number, teamLabel: string) {
    startTransition(async () => {
      try {
        const next = await removeRoomTeam(roomCode, teamId);
        setRoom(next);
        setMessage(`Removed ${teamLabel} from the lobby`);
        setError(null);
      } catch (err) {
        setError(
          err instanceof ApiError ? err.message : "Could not remove team",
        );
      }
    });
  }

  async function copyText(kind: "code" | "link", text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(kind);
      window.setTimeout(() => setCopied(null), 2000);
    } catch {
      setCopied(null);
    }
  }

  if (!ready) {
    return <p className="text-[var(--muted)]">Checking account…</p>;
  }

  if (!user) {
    return <p className="text-[var(--muted)]">Redirecting to log in…</p>;
  }

  if (!room) {
    return <p className="text-[var(--muted)]">{error ?? "Loading room…"}</p>;
  }

  const team = room.my_team;
  const canStart =
    room.is_host &&
    room.auction_status === "pending" &&
    room.teams.length >= 2;
  const statusLabel =
    STATUS_LABEL[room.auction_status] ?? room.auction_status;
  const orderMode = room.tournament.player_order_mode ?? "random";
  const orderLabel =
    orderMode === "by_role"
      ? `By role · ${formatRoleOrder(room.tournament.role_order)}`
      : "Random order";
  const theme = themeFromNotesAndName(
    room.tournament.name,
    room.tournament.notes,
  );

  return (
    <LeagueTheme theme={theme}>
    <div className="space-y-8">
      {room.auction_status === "pending" && (
        <LobbyLiveSync
          auctionId={room.auction_id}
          onChange={softRefresh}
          displayName={team?.name ?? user.username}
        />
      )}

      <header className="space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-[10px] uppercase tracking-[0.28em] text-[var(--accent)]">
              Auction room
            </p>
            <h1 className="mt-1 font-display text-4xl text-[var(--cream)] md:text-5xl">
              {room.tournament.name}
            </h1>
          </div>
          <span className="rounded-full border border-[var(--line)] px-3 py-1.5 text-xs uppercase tracking-wide text-[var(--muted)]">
            {statusLabel}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="inline-flex flex-wrap items-center gap-3 rounded-xl border border-[var(--line)] bg-[var(--panel)] px-4 py-3">
            <div>
              <p className="text-[10px] uppercase tracking-[0.2em] text-[var(--muted)]">
                Share code
              </p>
              <p className="font-display text-3xl tracking-[0.18em] text-[var(--accent)]">
                {room.room_code}
              </p>
            </div>
            <Button
              variant="secondary"
              type="button"
              onClick={() => void copyText("code", room.room_code)}
            >
              {copied === "code" ? "Copied" : "Copy code"}
            </Button>
            <Button
              variant="ghost"
              type="button"
              onClick={() =>
                void copyText(
                  "link",
                  `${window.location.origin}/rooms/${room.room_code}`,
                )
              }
            >
              {copied === "link" ? "Link copied" : "Copy invite link"}
            </Button>
          </div>
          <p className="max-w-sm text-sm text-[var(--muted)]">
            {room.player_count} players in the pool · {room.teams.length} team
            {room.teams.length === 1 ? "" : "s"} joined.
            <span className="mt-1 block text-[var(--cream)]">{orderLabel}</span>
          </p>
        </div>
      </header>

      {!team ? (
        <form
          onSubmit={onJoin}
          className="max-w-lg space-y-4 rounded-2xl border border-[var(--accent)]/35 bg-[var(--panel)] p-6"
        >
          <div>
            <h2 className="font-display text-2xl text-[var(--cream)]">
              Join this room
            </h2>
            <p className="mt-1 text-sm text-[var(--muted)]">
              Choose a team name your friends will see while bidding.
            </p>
          </div>
          <Field label="Team name">
            <Input
              required
              minLength={2}
              value={teamName}
              onChange={(e) => setTeamName(e.target.value)}
              placeholder="e.g. Night Owls"
              autoFocus
            />
          </Field>
          <Button type="submit" disabled={pending}>
            {pending ? "Joining…" : "Join auction"}
          </Button>
        </form>
      ) : (
        <section className="rounded-2xl border border-[var(--line)] bg-[var(--panel)] p-6">
          <p className="text-xs uppercase tracking-[0.2em] text-[var(--muted)]">
            Your seat
          </p>
          <p className="mt-1 font-display text-3xl text-[var(--cream)]">
            {team.name}{" "}
            <span className="text-[var(--accent)]">({team.short_code})</span>
          </p>
          <div className="mt-5 flex flex-wrap gap-3">
            <Link href={`/auctions/${room.auction_id}/team?room=${room.room_code}`}>
              <Button>
                {room.auction_status === "pending"
                  ? "Open team console"
                  : "Enter auction"}
              </Button>
            </Link>
            {room.is_host && (
              <Link href={`/auctions/${room.auction_id}/host?room=${room.room_code}`}>
                <Button variant="secondary">Host controls</Button>
              </Link>
            )}
            <Link href={`/auctions/${room.auction_id}/display`}>
              <Button variant="ghost">Display board</Button>
            </Link>
            <Link
              href={`/auctions/${room.auction_id}/scoreboard?teamId=${team.id}&room=${room.room_code}`}
            >
              <Button variant="ghost">Scoreboard</Button>
            </Link>
          </div>
          {room.auction_status === "pending" && !canStart && room.is_host && (
            <p className="mt-4 text-sm text-[var(--muted)]">
              Waiting for at least one more team before you can start.
            </p>
          )}
          {room.auction_status === "pending" && !room.is_host && (
            <p className="mt-4 text-sm text-[var(--muted)]">
              Waiting for the host to start — keep this page open or jump into
              the team console.
            </p>
          )}
        </section>
      )}

      {canStart && (
        <section className="rounded-2xl border border-[var(--accent)]/45 bg-[var(--panel)] p-6">
          <h2 className="font-display text-2xl text-[var(--cream)]">
            Ready when you are
          </h2>
          <p className="mt-2 max-w-xl text-sm text-[var(--muted)]">
            {room.player_count} players will come up one by one ({orderLabel}).
            Each team has a {room.tournament.default_budget}L purse, max{" "}
            {room.tournament.max_squad_size} players, and 5 pauses.
          </p>
          <Button className="mt-5" disabled={pending} onClick={onStartAuction}>
            {pending ? "Starting…" : "Start auction"}
          </Button>
        </section>
      )}

      <section className="rounded-2xl border border-[var(--line)] bg-[var(--panel)] p-6">
        <div className="flex items-center justify-between gap-3">
          <h2 className="font-display text-2xl text-[var(--cream)]">
            Teams in lobby
          </h2>
          {room.auction_status === "pending" ? (
            <span className="text-xs uppercase tracking-wide text-[var(--muted)]">
              Updates live
            </span>
          ) : (
            <Button variant="ghost" type="button" onClick={() => void refresh()}>
              Refresh
            </Button>
          )}
        </div>
        <ul className="mt-4 divide-y divide-[var(--line)]">
          {room.teams.length === 0 && (
            <li className="py-3 text-sm text-[var(--muted)]">
              Waiting for teams to join…
            </li>
          )}
          {room.teams.map((entry) => {
            const isYou = team?.id === entry.id;
            return (
              <li
                key={entry.id}
                className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm"
              >
                <span className="text-[var(--cream)]">
                  <span className="font-semibold text-[var(--accent)]">
                    {entry.short_code}
                  </span>
                  {" — "}
                  {entry.name}
                  {isYou && (
                    <span className="ml-2 text-[10px] uppercase tracking-wide text-[var(--accent)]">
                      You
                    </span>
                  )}
                </span>
                <span className="flex items-center gap-3">
                  <span className="text-[var(--muted)]">
                    {entry.owner_username ?? "player"}
                  </span>
                  {room.is_host && room.auction_status === "pending" && (
                      <Button
                        variant="ghost"
                        type="button"
                        disabled={pending}
                        onClick={() => onRemoveTeam(entry.id, entry.name)}
                      >
                        Remove
                      </Button>
                    )}
                </span>
              </li>
            );
          })}
        </ul>
      </section>

      {room.auction_status === "pending" && (
        <LobbyPlayerPool players={room.players ?? []} />
      )}

      {message && (
        <p className="text-sm text-[var(--success)]">{message}</p>
      )}
      {error && <p className="text-sm text-[var(--danger)]">{error}</p>}
    </div>
    </LeagueTheme>
  );
}
