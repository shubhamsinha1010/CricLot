"use client";

import { useEffect, useState } from "react";

import { apiRequest } from "@/lib/api/client";
import type { PlayerCareerStats } from "@/lib/api/types";

const FORMAT_LABEL: Record<string, string> = {
  t20: "T20",
  odi: "ODI",
  test: "Test",
  lista: "List A",
  firstclass: "First-class",
};

/** Career line under the player name; renders nothing when EntitySport has no data. */
export function PlayerCareerStatsLine({ playerId }: { playerId: number }) {
  // undefined = request failed (stay silent); null = player has no stats.
  const [stats, setStats] = useState<{ id: number; data?: PlayerCareerStats | null }>();

  useEffect(() => {
    let live = true;
    apiRequest<PlayerCareerStats | null>(`/api/v1/players/${playerId}/stats`, {
      auth: false,
    })
      .then((data) => live && setStats({ id: playerId, data }))
      .catch(() => live && setStats({ id: playerId }));
    return () => {
      live = false;
    };
  }, [playerId]);

  // Ignore a previous lot's stats while the next player's are loading.
  if (stats?.id !== playerId || stats.data === undefined) return null;
  const s = stats.data;
  if (!s) {
    return (
      <p className="mt-3 text-sm text-[var(--muted)]">No career stats available</p>
    );
  }

  const parts = [`${s.matches} matches`];
  if (s.runs) {
    parts.push(`${s.runs.toLocaleString()} runs`);
    if (s.batting_average) parts.push(`avg ${s.batting_average.toFixed(1)}`);
    if (s.strike_rate) parts.push(`SR ${s.strike_rate.toFixed(1)}`);
  }
  if (s.wickets) {
    parts.push(`${s.wickets} wkts`);
    if (s.economy) parts.push(`econ ${s.economy.toFixed(2)}`);
  }

  return (
    <p className="mt-3 text-sm text-[var(--muted)]">
      <span className="mr-2 text-xs uppercase tracking-[0.2em] text-[var(--accent)]">
        {FORMAT_LABEL[s.format] ?? s.format} career
      </span>
      {parts.join(" · ")}
    </p>
  );
}
