"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState, useTransition } from "react";

import { useAuthUser } from "@/features/auth/components/AuthPanel";
import { getCompetition } from "@/features/catalog/api";
import type { CatalogCompetitionDetail } from "@/features/catalog/types";
import { createRoom } from "@/features/rooms/api";
import { ApiError } from "@/lib/api/client";
import type { PlayerOrderMode, PlayerRole } from "@/lib/api/types";
import { formatRole, formatUnits } from "@/shared/lib/format";
import { Button } from "@/shared/ui/Button";

const DEFAULT_ROLE_ORDER: PlayerRole[] = ["bat", "ar", "wk", "bowl"];

export function CompetitionDetail({ competitionId }: { competitionId: number }) {
  const router = useRouter();
  const { user } = useAuthUser();
  const [detail, setDetail] = useState<CatalogCompetitionDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [roleFilter, setRoleFilter] = useState<string>("all");
  const [orderMode, setOrderMode] = useState<PlayerOrderMode>("random");
  const [roleOrder, setRoleOrder] = useState<PlayerRole[]>(DEFAULT_ROLE_ORDER);
  const [pending, startTransition] = useTransition();

  useEffect(() => {
    let cancelled = false;
    getCompetition(competitionId)
      .then((data) => {
        if (!cancelled) setDetail(data);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : "Failed to load players");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [competitionId]);

  const players = useMemo(() => {
    if (!detail) return [];
    if (roleFilter === "all") return detail.players;
    return detail.players.filter((p) => p.role === roleFilter);
  }, [detail, roleFilter]);

  function moveRole(index: number, direction: -1 | 1) {
    setRoleOrder((current) => {
      const next = [...current];
      const target = index + direction;
      if (target < 0 || target >= next.length) return current;
      [next[index], next[target]] = [next[target], next[index]];
      return next;
    });
  }

  if (error && !detail) {
    return <p className="text-[var(--danger)]">{error}</p>;
  }
  if (!detail) {
    return <p className="text-[var(--muted)]">Fetching squads…</p>;
  }

  return (
    <div className="space-y-8">
      <div className="space-y-2">
        <Link href="/catalog" className="text-sm text-[var(--accent)] underline">
          ← All leagues
        </Link>
        <p className="text-xs uppercase tracking-[0.25em] text-[var(--accent)]">
          {detail.category ?? "league"} · {detail.squad_count} squads
        </p>
        <h1 className="font-display text-5xl text-[var(--cream)]">{detail.title}</h1>
        <p className="text-[var(--muted)]">
          {detail.player_count} players available for auction
          {detail.season ? ` · Season ${detail.season}` : ""}
        </p>
      </div>

      <section className="max-w-xl space-y-4 rounded-2xl border border-[var(--line)] bg-[var(--panel)] p-5">
        <div>
          <h2 className="font-display text-2xl text-[var(--cream)]">
            Player order
          </h2>
          <p className="mt-1 text-sm text-[var(--muted)]">
            Choose how players come onto the block when the auction starts.
          </p>
        </div>

        <div className="grid gap-2 sm:grid-cols-2">
          {(
            [
              ["random", "Random", "Every player is shuffled."],
              [
                "by_role",
                "By role",
                "Auction all of one role before the next.",
              ],
            ] as const
          ).map(([value, label, hint]) => (
            <button
              key={value}
              type="button"
              onClick={() => setOrderMode(value)}
              className={`rounded-xl border px-4 py-3 text-left transition ${
                orderMode === value
                  ? "border-[var(--accent)] bg-[var(--accent)]/10"
                  : "border-[var(--line)] hover:border-[var(--accent)]/50"
              }`}
            >
              <span className="block font-semibold text-[var(--cream)]">
                {label}
              </span>
              <span className="mt-1 block text-xs text-[var(--muted)]">
                {hint}
              </span>
            </button>
          ))}
        </div>

        {orderMode === "by_role" && (
          <div className="space-y-2">
            <p className="text-xs uppercase tracking-[0.2em] text-[var(--muted)]">
              Role preference (first → last)
            </p>
            <ol className="space-y-2">
              {roleOrder.map((role, index) => (
                <li
                  key={role}
                  className="flex items-center justify-between gap-3 rounded-lg border border-[var(--line)] bg-[var(--panel-deep)] px-3 py-2"
                >
                  <span className="text-sm text-[var(--cream)]">
                    <span className="mr-2 text-[var(--muted)]">{index + 1}.</span>
                    {formatRole(role)}
                  </span>
                  <span className="flex gap-1">
                    <button
                      type="button"
                      aria-label={`Move ${formatRole(role)} up`}
                      disabled={index === 0}
                      onClick={() => moveRole(index, -1)}
                      className="rounded border border-[var(--line)] px-2 py-1 text-xs text-[var(--muted)] disabled:opacity-30"
                    >
                      ↑
                    </button>
                    <button
                      type="button"
                      aria-label={`Move ${formatRole(role)} down`}
                      disabled={index === roleOrder.length - 1}
                      onClick={() => moveRole(index, 1)}
                      className="rounded border border-[var(--line)] px-2 py-1 text-xs text-[var(--muted)] disabled:opacity-30"
                    >
                      ↓
                    </button>
                  </span>
                </li>
              ))}
            </ol>
            <p className="text-xs text-[var(--muted)]">
              Within each role, players are still shuffled.
            </p>
          </div>
        )}
      </section>

      <div className="flex flex-wrap items-center gap-3">
        <Button
          disabled={pending}
          onClick={() => {
            if (!user) {
              router.push(`/login?next=/catalog/${competitionId}`);
              return;
            }
            startTransition(async () => {
              try {
                const room = await createRoom(competitionId, {
                  player_order_mode: orderMode,
                  role_order: orderMode === "by_role" ? roleOrder : undefined,
                });
                router.push(`/rooms/${room.room_code}`);
              } catch (err) {
                setError(
                  err instanceof ApiError ? err.message : "Could not create room",
                );
              }
            });
          }}
        >
          {pending
            ? "Creating room…"
            : user
              ? `Create auction room (${detail.player_count} players)`
              : "Log in to create room"}
        </Button>
        <p className="text-sm text-[var(--muted)]">
          {user
            ? "You get a shareable room code. Friends sign in and join with a team name."
            : "You need an account first — the host owns the room and gets the share code."}
        </p>
      </div>
      {error && <p className="text-sm text-[var(--danger)]">{error}</p>}

      <div className="flex flex-wrap gap-2">
        {(
          [
            ["all", "All"],
            ["bat", "Batter"],
            ["bowl", "Bowler"],
            ["ar", "All-rounder"],
            ["wk", "Wicket-keeper"],
          ] as const
        ).map(([role, label]) => (
          <button
            key={role}
            type="button"
            onClick={() => setRoleFilter(role)}
            className={`rounded-md px-3 py-1.5 text-sm ${
              roleFilter === role
                ? "bg-[var(--accent)] text-[var(--ink)]"
                : "border border-[var(--line)] text-[var(--muted)]"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="overflow-hidden rounded-xl border border-[var(--line)]">
        <table className="w-full text-left text-sm">
          <thead className="bg-[var(--panel)] text-[var(--muted)]">
            <tr>
              <th className="px-4 py-3 font-medium">Player</th>
              <th className="px-4 py-3 font-medium">Role</th>
              <th className="px-4 py-3 font-medium">Squad</th>
              <th className="px-4 py-3 font-medium">Nationality</th>
              <th className="px-4 py-3 font-medium">Base</th>
            </tr>
          </thead>
          <tbody>
            {players.map((player) => (
              <tr
                key={player.external_id}
                className="border-t border-[var(--line)] bg-[var(--panel-deep)]"
              >
                <td className="px-4 py-3 text-[var(--cream)]">{player.name}</td>
                <td className="px-4 py-3 text-[var(--muted)]">
                  {formatRole(player.role)}
                </td>
                <td className="px-4 py-3 text-[var(--muted)]">
                  {player.team_abbr || player.team_name || "—"}
                </td>
                <td className="px-4 py-3 text-[var(--muted)]">
                  {player.nationality || "—"}
                </td>
                <td className="px-4 py-3 text-[var(--accent)]">
                  {formatUnits(player.suggested_base_price)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
