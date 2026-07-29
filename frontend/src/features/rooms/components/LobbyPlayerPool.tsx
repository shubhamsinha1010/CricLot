"use client";

import { useMemo, useState } from "react";

import type { Player } from "@/lib/api/types";
import { formatRole, formatUnits } from "@/shared/lib/format";
import { Input } from "@/shared/ui/Input";

const ROLE_FILTERS = [
  { value: "all", label: "All roles" },
  { value: "bat", label: "Batters" },
  { value: "bowl", label: "Bowlers" },
  { value: "ar", label: "All-rounders" },
  { value: "wk", label: "Wicket-keepers" },
] as const;

export function LobbyPlayerPool({ players }: { players: Player[] }) {
  const [query, setQuery] = useState("");
  const [role, setRole] = useState<(typeof ROLE_FILTERS)[number]["value"]>("all");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return players.filter((player) => {
      if (role !== "all" && player.role.toLowerCase() !== role) return false;
      if (!q) return true;
      const hay = [
        player.name,
        player.squad_name ?? "",
        player.nationality ?? "",
        formatRole(player.role),
      ]
        .join(" ")
        .toLowerCase();
      return hay.includes(q);
    });
  }, [players, query, role]);

  return (
    <section className="rounded-2xl border border-[var(--line)] bg-[var(--panel)] p-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="font-display text-2xl text-[var(--cream)]">
            Player pool
          </h2>
          <p className="mt-1 text-sm text-[var(--muted)]">
            {players.length} players · browse before the auction starts
          </p>
        </div>
        <p className="text-xs text-[var(--muted)]">
          Showing {filtered.length}
          {filtered.length !== players.length ? ` of ${players.length}` : ""}
        </p>
      </div>

      <div className="mt-4 flex flex-wrap gap-3">
        <div className="min-w-[12rem] flex-1">
          <Input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search name, squad, nation…"
            aria-label="Search player pool"
          />
        </div>
        <select
          value={role}
          onChange={(e) =>
            setRole(e.target.value as (typeof ROLE_FILTERS)[number]["value"])
          }
          className="rounded-xl border border-[var(--line)] bg-[var(--panel-deep)] px-3 py-2 text-sm text-[var(--cream)]"
          aria-label="Filter by role"
        >
          {ROLE_FILTERS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </div>

      <ul className="mt-4 max-h-80 divide-y divide-[var(--line)] overflow-y-auto rounded-xl border border-[var(--line)]">
        {filtered.length === 0 ? (
          <li className="px-4 py-6 text-sm text-[var(--muted)]">
            No players match that filter.
          </li>
        ) : (
          filtered.map((player) => (
            <li
              key={player.id}
              className="flex items-baseline justify-between gap-3 px-4 py-2.5 text-sm"
            >
              <div className="min-w-0">
                <p className="truncate text-[var(--cream)]">{player.name}</p>
                <p className="mt-0.5 text-xs text-[var(--muted)]">
                  {formatRole(player.role)}
                  {player.squad_name ? ` · ${player.squad_name}` : ""}
                  {player.nationality ? ` · ${player.nationality}` : ""}
                </p>
              </div>
              <span className="shrink-0 text-[var(--accent)]">
                {formatUnits(player.base_price)}
              </span>
            </li>
          ))
        )}
      </ul>
    </section>
  );
}
