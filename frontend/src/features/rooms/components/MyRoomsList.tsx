"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { useAuthUser } from "@/features/auth/components/AuthPanel";
import { listMyRooms, type RoomSummary } from "@/features/rooms/api";
import { ApiError } from "@/lib/api/client";

const STATUS_LABEL: Record<string, string> = {
  pending: "Lobby",
  live: "Live",
  paused: "Paused",
  completed: "Done",
};

export function MyRoomsList() {
  const router = useRouter();
  const { user, ready } = useAuthUser();
  const [rooms, setRooms] = useState<RoomSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!ready) return;
    if (!user) {
      router.replace("/login?next=/rooms");
      return;
    }
    void listMyRooms()
      .then(setRooms)
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : "Failed to load rooms"),
      );
  }, [ready, user, router]);

  if (!ready || (!user && !error)) {
    return <p className="text-[var(--muted)]">Loading…</p>;
  }

  if (error) {
    return <p className="text-[var(--danger)]">{error}</p>;
  }

  if (!rooms) {
    return <p className="text-[var(--muted)]">Loading your rooms…</p>;
  }

  if (rooms.length === 0) {
    return (
      <div className="space-y-3 text-[var(--muted)]">
        <p>No auction rooms yet.</p>
        <p className="text-sm">
          <Link href="/catalog" className="text-[var(--accent)] underline">
            Create one from a league
          </Link>{" "}
          or{" "}
          <Link href="/join" className="text-[var(--accent)] underline">
            join with a code
          </Link>
          .
        </p>
      </div>
    );
  }

  return (
    <ul className="space-y-3">
      {rooms.map((room) => {
        const live =
          room.auction_status === "live" || room.auction_status === "paused";
        return (
          <li
            key={room.room_code}
            className={`rounded-2xl border bg-[var(--panel)] p-5 transition hover:border-[var(--accent)] ${
              live ? "border-[var(--accent)]/50" : "border-[var(--line)]"
            }`}
          >
            <Link href={`/rooms/${room.room_code}`} className="block">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="font-display text-2xl text-[var(--cream)]">
                  {room.name}
                </h2>
                <span className="font-display tracking-[0.2em] text-[var(--accent)]">
                  {room.room_code}
                </span>
              </div>
              <div className="mt-3 flex flex-wrap items-center gap-2 text-sm text-[var(--muted)]">
                <span
                  className={`rounded-full border px-2 py-0.5 text-xs uppercase tracking-wide ${
                    live
                      ? "border-[var(--success)]/40 text-[var(--success)]"
                      : "border-[var(--line)] text-[var(--muted)]"
                  }`}
                >
                  {STATUS_LABEL[room.auction_status] ?? room.auction_status}
                </span>
                {room.is_host && <span>Host</span>}
                {room.team_name && <span>{room.team_name}</span>}
                <span>
                  {room.team_count} teams · {room.player_count} players
                </span>
              </div>
            </Link>
            <div className="mt-4 flex flex-wrap gap-3 text-sm">
              <Link
                href={`/rooms/${room.room_code}`}
                className="text-[var(--accent)] underline"
              >
                Open lobby
              </Link>
              <Link
                href={`/auctions/${room.auction_id}/scoreboard?room=${room.room_code}`}
                className="text-[var(--muted)] underline hover:text-[var(--cream)]"
              >
                Scoreboard
              </Link>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
