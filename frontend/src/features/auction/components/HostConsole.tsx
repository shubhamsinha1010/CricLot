"use client";

import Link from "next/link";
import { useState, useTransition } from "react";

import {
  pauseAuction,
  reauctionUnsold,
  resumeAuction,
  settleLot,
  startAuction,
} from "@/features/tournament/api";
import { AuctionBoard } from "@/features/auction/components/AuctionBoard";
import { HostQueuePanel } from "@/features/auction/components/HostQueuePanel";
import { ApiError } from "@/lib/api/client";
import type { AuctionState } from "@/lib/api/types";
import { formatUnits } from "@/shared/lib/format";
import { Button } from "@/shared/ui/Button";

export function HostConsole({
  auctionId,
  hostKey,
}: {
  auctionId: number;
  hostKey?: string;
}) {
  const [message, setMessage] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  /** Ending a lot early is irreversible, so ask first. */
  function forceSettle(state: AuctionState) {
    const lot = state.current_lot;
    const leader = state.teams.find((t) => t.id === lot?.leading_team_id);
    const outcome = leader
      ? `sell ${lot?.player.name} to ${leader.name} for ${formatUnits(lot?.current_price ?? 0)}`
      : `mark ${lot?.player.name} unsold (no bids yet)`;
    if (!window.confirm(`End this lot now and ${outcome}?`)) return;
    run(() => settleLot(auctionId, hostKey), "Lot settled — next player");
  }

  function run(action: () => Promise<unknown>, ok: string) {
    startTransition(async () => {
      try {
        await action();
        setMessage(ok);
      } catch (err) {
        setMessage(err instanceof ApiError ? err.message : "Action failed");
      }
    });
  }

  return (
    <AuctionBoard
      auctionId={auctionId}
      accentLabel="Host console"
      chatSenderName="Host"
      footer={(state) => {
        const hostPaused =
          state.status === "paused" &&
          state.pause_ends_at == null &&
          state.paused_by_team_id == null;
        const revealing =
          state.current_lot?.status === "sold" ||
          state.current_lot?.status === "unsold";
        const canControlLot =
          state.status === "live" && !revealing && !!state.current_lot;

        return (
          <div className="rounded-2xl border border-[var(--line)] bg-[var(--panel)] px-5 py-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-xs uppercase tracking-[0.2em] text-[var(--muted)]">
                  Host controls
                </p>
                <p className="mt-1 text-sm text-[var(--cream)]">
                  {state.status === "pending"
                    ? "Start when teams are ready — or tweak the upcoming queue below."
                    : revealing
                      ? "Sold/unsold reveal — next player in a moment."
                      : state.status === "live"
                        ? "Pause freezes the clock. Manage who comes next in the queue."
                        : state.status === "paused"
                          ? hostPaused
                            ? "Paused by you — resume when ready."
                            : "Team pause — resume early or wait for auto-resume."
                          : state.can_reauction_unsold
                            ? `${state.unsold_count} unsold — start another round or wrap up.`
                            : state.unsold_count > 0
                              ? "Auction finished — all squads are full."
                              : "Auction finished."}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {state.status === "pending" && (
                  <Button
                    disabled={pending}
                    onClick={() =>
                      run(
                        () => startAuction(auctionId, hostKey),
                        "Auction started",
                      )
                    }
                  >
                    Start auction
                  </Button>
                )}
                {state.can_reauction_unsold && (
                  <Button
                    disabled={pending}
                    onClick={() =>
                      run(
                        () => reauctionUnsold(auctionId, hostKey),
                        "Unsold round started",
                      )
                    }
                  >
                    Re-auction unsold ({state.unsold_count})
                  </Button>
                )}
                {(state.status === "completed" || state.can_reauction_unsold) && (
                  <Link href={`/auctions/${auctionId}/scoreboard`}>
                    <Button variant="secondary">Results & export</Button>
                  </Link>
                )}
                {canControlLot && (
                  <>
                    <Button
                      variant="secondary"
                      disabled={pending}
                      onClick={() =>
                        run(
                          () =>
                            pauseAuction(auctionId, {
                              hostKey,
                              asHost: true,
                            }),
                          "Auction paused",
                        )
                      }
                    >
                      Pause
                    </Button>
                    <Button
                      variant="danger"
                      disabled={pending}
                      onClick={() => forceSettle(state)}
                    >
                      Force sell / unsold
                    </Button>
                  </>
                )}
                {state.status === "paused" && (
                  <>
                    <Button
                      disabled={pending}
                      onClick={() =>
                        run(
                          () =>
                            resumeAuction(auctionId, {
                              hostKey,
                              asHost: true,
                            }),
                          "Resumed",
                        )
                      }
                    >
                      Resume
                    </Button>
                    <Button
                      variant="danger"
                      disabled={pending}
                      onClick={() => forceSettle(state)}
                    >
                      Force sell / unsold
                    </Button>
                  </>
                )}
              </div>
            </div>
            <HostQueuePanel
              auctionId={auctionId}
              hostKey={hostKey}
              state={state}
              pending={pending}
              onAction={run}
            />
            {message && (
              <p className="mt-3 text-sm text-[var(--muted)]">{message}</p>
            )}
          </div>
        );
      }}
    />
  );
}
