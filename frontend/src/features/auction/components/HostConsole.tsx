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
import { ApiError } from "@/lib/api/client";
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
                    ? "Start when teams are ready."
                    : revealing
                      ? "Sold/unsold reveal — next player in a moment."
                      : state.status === "live"
                        ? "Pause freezes the clock until you resume."
                        : state.status === "paused"
                          ? hostPaused
                            ? "Paused by you — resume when ready."
                            : "Team pause — resume early or wait for auto-resume."
                          : state.can_reauction_unsold
                            ? `${state.unsold_count} unsold — start another round or wrap up.`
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
                    <Button variant="secondary">Sold / unsold list</Button>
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
                      onClick={() =>
                        run(
                          () => settleLot(auctionId, hostKey),
                          "Lot settled — next player",
                        )
                      }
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
                      onClick={() =>
                        run(() => settleLot(auctionId, hostKey), "Lot settled")
                      }
                    >
                      Force sell / unsold
                    </Button>
                  </>
                )}
              </div>
            </div>
            {message && (
              <p className="mt-3 text-sm text-[var(--muted)]">{message}</p>
            )}
          </div>
        );
      }}
    />
  );
}
