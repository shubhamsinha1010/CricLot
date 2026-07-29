"use client";

import type { AuctionState } from "@/lib/api/types";
import { formatRole, formatUnits } from "@/shared/lib/format";

export function AuctionResultsLists({ state }: { state: AuctionState }) {
  const sold = state.sold_lots ?? [];
  const unsold = state.unsold_lots ?? [];

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <section className="rounded-2xl border border-[var(--line)] bg-[var(--panel)] p-5">
        <div className="flex items-baseline justify-between gap-3">
          <h2 className="font-display text-2xl text-[var(--cream)]">Sold</h2>
          <span className="text-xs text-[var(--muted)]">{sold.length} players</span>
        </div>
        {sold.length === 0 ? (
          <p className="mt-4 text-sm text-[var(--muted)]">
            No players sold yet.
          </p>
        ) : (
          <ul className="mt-4 max-h-96 divide-y divide-[var(--line)] overflow-y-auto">
            {sold.map((lot) => (
              <li
                key={lot.lot_id}
                className="flex items-baseline justify-between gap-3 py-2.5 text-sm"
              >
                <div className="min-w-0">
                  <p className="truncate text-[var(--cream)]">
                    {lot.player.name}
                  </p>
                  <p className="mt-0.5 text-xs text-[var(--muted)]">
                    {formatRole(lot.player.role)}
                    {lot.player.squad_name ? ` · ${lot.player.squad_name}` : ""}
                    {" · "}
                    <span className="text-[var(--accent)]">
                      {lot.team_short_code}
                    </span>{" "}
                    {lot.team_name}
                  </p>
                </div>
                <span className="shrink-0 font-display text-lg text-[var(--accent)]">
                  {formatUnits(lot.sold_price)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="rounded-2xl border border-[var(--line)] bg-[var(--panel)] p-5">
        <div className="flex items-baseline justify-between gap-3">
          <h2 className="font-display text-2xl text-[var(--cream)]">Unsold</h2>
          <span className="text-xs text-[var(--muted)]">
            {unsold.length} players
          </span>
        </div>
        {unsold.length === 0 ? (
          <p className="mt-4 text-sm text-[var(--muted)]">
            No unsold players
            {state.status === "completed" ? "." : " yet."}
          </p>
        ) : (
          <ul className="mt-4 max-h-96 divide-y divide-[var(--line)] overflow-y-auto">
            {unsold.map((lot) => (
              <li
                key={lot.lot_id}
                className="flex items-baseline justify-between gap-3 py-2.5 text-sm"
              >
                <div className="min-w-0">
                  <p className="truncate text-[var(--cream)]">
                    {lot.player.name}
                  </p>
                  <p className="mt-0.5 text-xs text-[var(--muted)]">
                    {formatRole(lot.player.role)}
                    {lot.player.squad_name ? ` · ${lot.player.squad_name}` : ""}
                    {lot.player.nationality
                      ? ` · ${lot.player.nationality}`
                      : ""}
                  </p>
                </div>
                <span className="shrink-0 text-[var(--muted)]">
                  base {formatUnits(lot.opening_price)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
