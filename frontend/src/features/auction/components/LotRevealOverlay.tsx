"use client";

import { PlayerPhoto } from "@/features/auction/components/PlayerPhoto";
import { useEffect, useRef } from "react";

import type { AuctionState, LotRead } from "@/lib/api/types";
import { formatRole, formatUnits } from "@/shared/lib/format";
import { useLotCountdown } from "@/features/auction/hooks/useAuctionRoom";
import { playRevealCue } from "@/features/auction/lib/auctionSfx";

export function isRevealLot(lot: LotRead | null | undefined): boolean {
  return lot?.status === "sold" || lot?.status === "unsold";
}

export function LotRevealOverlay({
  state,
  lot,
}: {
  state: AuctionState;
  lot: LotRead;
}) {
  const remainingMs = useLotCountdown(state.reveal_ends_at, state.server_time);
  const sold =
    lot.status === "sold" &&
    lot.sold_to_team_id != null &&
    lot.sold_price != null;
  const buyer = sold
    ? state.teams.find((t) => t.id === lot.sold_to_team_id)
    : null;
  const playedKey = useRef<string | null>(null);

  useEffect(() => {
    const key = `${lot.id}:${lot.status}`;
    if (playedKey.current === key) return;
    playedKey.current = key;
    playRevealCue(sold ? "sold" : "unsold", key);
  }, [lot.id, lot.status, sold]);

  return (
    <div
      className={`lot-reveal fixed inset-0 z-50 flex items-center justify-center px-4 ${
        sold ? "lot-reveal--sold" : "lot-reveal--unsold"
      }`}
      role="status"
      aria-live="assertive"
    >
      <div className="lot-reveal-flash" aria-hidden />
      <div className="relative w-full max-w-2xl text-center">
        <p
          className={`lot-reveal-stamp font-display tracking-[0.12em] ${
            sold
              ? "text-6xl text-[var(--accent)] md:text-8xl"
              : "text-5xl text-[var(--muted)] md:text-7xl"
          }`}
        >
          {sold ? "SOLD" : "UNSOLD"}
        </p>
        <div className="mt-4 flex justify-center">
          <PlayerPhoto name={lot.player.name} theme={state.theme} />
        </div>
        <h2 className="mt-4 font-display text-4xl leading-none text-[var(--cream)] md:text-6xl">
          {lot.player.name}
        </h2>
        <p className="mt-3 text-sm text-[var(--muted)]">
          {formatRole(lot.player.role)}
          {lot.player.squad_name ? ` · ${lot.player.squad_name}` : ""}
        </p>

        {sold ? (
          <div className="lot-reveal-price mt-8 space-y-2">
            <p className="font-display text-5xl text-[var(--accent)] md:text-7xl">
              {formatUnits(lot.sold_price ?? lot.current_price)}
            </p>
            <p className="text-lg text-[var(--cream)] md:text-xl">
              to{" "}
              <span className="font-semibold text-[var(--accent)]">
                {buyer?.short_code ?? "Team"}
              </span>
              {buyer ? ` · ${buyer.name}` : ""}
            </p>
          </div>
        ) : (
          <p className="mt-8 text-lg text-[var(--muted)]">
            No bids — this player goes unsold.
          </p>
        )}

        <p className="mt-10 text-xs uppercase tracking-[0.25em] text-[var(--muted)]">
          Next player in {Math.max(1, Math.ceil(remainingMs / 1000))}s
        </p>
      </div>
    </div>
  );
}
