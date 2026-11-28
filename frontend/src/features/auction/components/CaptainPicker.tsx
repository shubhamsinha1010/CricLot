"use client";

import { useState, useTransition } from "react";

import { setTeamLeadership } from "@/features/auction/api/points";
import { ApiError } from "@/lib/api/client";
import type { SquadPlayer } from "@/lib/api/types";
import { formatRole } from "@/shared/lib/format";
import { Button } from "@/shared/ui/Button";

/**
 * Team owner picks C (×3) and VC (×2) from their bought squad.
 * CricBattle-style multipliers applied on match points.
 */
export function CaptainPicker({
  auctionId,
  teamKey,
  players,
  captainPlayerId,
  viceCaptainPlayerId,
  onSaved,
}: {
  auctionId: number;
  teamKey?: string;
  players: SquadPlayer[];
  captainPlayerId?: number | null;
  viceCaptainPlayerId?: number | null;
  onSaved?: (captainId: number | null, vcId: number | null) => void;
}) {
  const [captainId, setCaptainId] = useState<number | null>(
    captainPlayerId ?? null,
  );
  const [vcId, setVcId] = useState<number | null>(viceCaptainPlayerId ?? null);
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  if (players.length === 0) {
    return (
      <p className="text-sm text-[var(--muted)]">
        Buy players in the auction first, then pick captain and vice-captain.
      </p>
    );
  }

  function save() {
    startTransition(async () => {
      try {
        setError(null);
        setNote(null);
        const result = await setTeamLeadership(
          auctionId,
          { captain_player_id: captainId, vice_captain_player_id: vcId },
          teamKey,
        );
        setNote("Saved. Captain gets ×3 points, vice-captain ×2.");
        onSaved?.(result.captain_player_id, result.vice_captain_player_id);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Could not save");
      }
    });
  }

  return (
    <section className="rounded-2xl border border-[var(--line)] bg-[var(--panel)] p-5">
      <h2 className="font-display text-2xl text-[var(--cream)]">
        Captain & vice-captain
      </h2>
      <p className="mt-1 text-sm text-[var(--muted)]">
        Like CricBattle: captain scores ×3, vice-captain ×2 on match points.
        If you skip this, we default to your two highest buys.
      </p>

      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <label className="block text-xs text-[var(--muted)]">
          Captain (×3)
          <select
            className="mt-1 w-full rounded-md border border-[var(--line)] bg-[var(--panel-deep)] px-3 py-2.5 text-[var(--cream)] outline-none focus:border-[var(--accent)]"
            value={captainId ?? ""}
            onChange={(e) => {
              const next = e.target.value ? Number(e.target.value) : null;
              setCaptainId(next);
              if (next != null && next === vcId) setVcId(null);
            }}
          >
            <option value="">Not set</option>
            {players.map((p) => (
              <option key={p.id} value={p.id} disabled={p.id === vcId}>
                {p.name} · {formatRole(p.role)}
              </option>
            ))}
          </select>
        </label>
        <label className="block text-xs text-[var(--muted)]">
          Vice-captain (×2)
          <select
            className="mt-1 w-full rounded-md border border-[var(--line)] bg-[var(--panel-deep)] px-3 py-2.5 text-[var(--cream)] outline-none focus:border-[var(--accent)]"
            value={vcId ?? ""}
            onChange={(e) => {
              const next = e.target.value ? Number(e.target.value) : null;
              setVcId(next);
              if (next != null && next === captainId) setCaptainId(null);
            }}
          >
            <option value="">Not set</option>
            {players.map((p) => (
              <option key={p.id} value={p.id} disabled={p.id === captainId}>
                {p.name} · {formatRole(p.role)}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-3">
        <Button type="button" disabled={pending} onClick={save}>
          Save leadership
        </Button>
        {note && <p className="text-sm text-[var(--success)]">{note}</p>}
        {error && <p className="text-sm text-[var(--danger)]">{error}</p>}
      </div>
    </section>
  );
}
