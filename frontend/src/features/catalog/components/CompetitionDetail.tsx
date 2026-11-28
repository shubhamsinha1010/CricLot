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
import { Input } from "@/shared/ui/Input";

const DEFAULT_ROLE_ORDER: PlayerRole[] = ["bat", "ar", "wk", "bowl"];

interface Rules {
  default_budget: number;
  default_base_price: number;
  bid_increment: number;
  hold_seconds: number;
  max_squad_size: number;
}

const CLASSIC_RULES: Rules = {
  default_budget: 200,
  default_base_price: 1,
  bid_increment: 1,
  hold_seconds: 30,
  max_squad_size: 13,
};

// Shorter game night: smaller squads and a faster clock.
const QUICK_RULES: Rules = {
  default_budget: 120,
  default_base_price: 1,
  bid_increment: 1,
  hold_seconds: 15,
  max_squad_size: 11,
};

const RULE_FIELDS: {
  key: keyof Rules;
  label: string;
  min: number;
  max: number;
}[] = [
  { key: "default_budget", label: "Team purse (L)", min: 10, max: 1000 },
  { key: "default_base_price", label: "Base price (L)", min: 1, max: 100 },
  { key: "bid_increment", label: "Min raise (L)", min: 1, max: 50 },
  { key: "hold_seconds", label: "Bid timer (sec)", min: 5, max: 300 },
  { key: "max_squad_size", label: "Squad size", min: 1, max: 30 },
];

/** Returns a message when the rules can't produce a playable auction. */
function validateRules(rules: Rules): string | null {
  for (const field of RULE_FIELDS) {
    const value = rules[field.key];
    if (!Number.isInteger(value) || value < field.min || value > field.max) {
      return `${field.label} must be between ${field.min} and ${field.max}.`;
    }
  }
  const needed = rules.default_base_price * rules.max_squad_size;
  if (rules.default_budget < needed) {
    return `Purse ${rules.default_budget}L can't fill ${rules.max_squad_size} players at ${rules.default_base_price}L each (needs ${needed}L).`;
  }
  return null;
}

export function CompetitionDetail({ competitionId }: { competitionId: number }) {
  const router = useRouter();
  const { user } = useAuthUser();
  const [detail, setDetail] = useState<CatalogCompetitionDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [roleFilter, setRoleFilter] = useState<string>("all");
  const [search, setSearch] = useState("");
  const [rules, setRules] = useState<Rules>(CLASSIC_RULES);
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
    const q = search.trim().toLowerCase();
    return detail.players.filter((p) => {
      if (roleFilter !== "all" && p.role !== roleFilter) return false;
      if (!q) return true;
      return (
        p.name.toLowerCase().includes(q) ||
        (p.team_name ?? "").toLowerCase().includes(q) ||
        (p.nationality ?? "").toLowerCase().includes(q)
      );
    });
  }, [detail, roleFilter, search]);

  const rulesError = validateRules(rules);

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

      <section className="max-w-xl space-y-4 rounded-2xl border border-[var(--line)] bg-[var(--panel)] p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="font-display text-2xl text-[var(--cream)]">
              Auction rules
            </h2>
            <p className="mt-1 text-sm text-[var(--muted)]">
              Set the purse, pace and squad size before you create the room.
            </p>
          </div>
          <div className="flex gap-2">
            {(
              [
                ["Classic", CLASSIC_RULES],
                ["Quick game", QUICK_RULES],
              ] as const
            ).map(([label, preset]) => (
              <button
                key={label}
                type="button"
                onClick={() => setRules(preset)}
                className="rounded-md border border-[var(--line)] px-3 py-1.5 text-xs text-[var(--muted)] transition hover:border-[var(--accent)] hover:text-[var(--cream)]"
              >
                {label}
              </button>
            ))}
          </div>
        </div>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          {RULE_FIELDS.map((field) => (
            <label key={field.key} className="block text-xs text-[var(--muted)]">
              {field.label}
              <Input
                type="number"
                inputMode="numeric"
                min={field.min}
                max={field.max}
                value={Number.isNaN(rules[field.key]) ? "" : rules[field.key]}
                onChange={(e) =>
                  setRules((current) => ({
                    ...current,
                    [field.key]: e.target.valueAsNumber,
                  }))
                }
                className="mt-1"
              />
            </label>
          ))}
        </div>
        {rulesError && (
          <p role="alert" className="text-sm text-[var(--danger)]">
            {rulesError}
          </p>
        )}
      </section>

      <div className="flex flex-wrap items-center gap-3">
        <Button
          disabled={pending || (!!user && rulesError !== null)}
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
                  ...rules,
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

      <Input
        type="search"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        placeholder="Search player, team or country…"
        aria-label="Search players"
        className="max-w-md"
      />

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
        {players.length === 0 && (
          <p className="px-4 py-6 text-center text-sm text-[var(--muted)]">
            No players match your search.
          </p>
        )}
      </div>
    </div>
  );
}
