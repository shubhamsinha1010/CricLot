"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState, useTransition } from "react";

import {
  pauseAuction,
  placeBid,
  resumeAuction,
} from "@/features/tournament/api";
import {
  useAuctionRoom,
  useLotCountdown,
} from "@/features/auction/hooks/useAuctionRoom";
import { TeamRosters } from "@/features/auction/components/TeamRosters";
import {
  isRevealLot,
  LotRevealOverlay,
} from "@/features/auction/components/LotRevealOverlay";
import { RecentBidsList } from "@/features/auction/components/RecentBidsList";
import { ApiError } from "@/lib/api/client";
import type { AuctionState } from "@/lib/api/types";
import {
  formatRole,
  formatUnits,
  formatAuctionStatus,
  secondsLabel,
} from "@/shared/lib/format";
import { Button } from "@/shared/ui/Button";
import { Input } from "@/shared/ui/Input";

function minimumBid(state: AuctionState): number {
  const lot = state.current_lot;
  if (!lot) return 0;
  if (lot.leading_team_id == null) return lot.opening_price;
  return lot.current_price + state.bid_increment;
}

const BID_RAISES = [1, 5, 10] as const;

function bidAmounts(state: AuctionState): number[] {
  const lot = state.current_lot;
  if (!lot) return [];
  if (lot.leading_team_id == null) {
    const opening = lot.opening_price;
    const amounts = BID_RAISES.map((raise) => Math.max(opening, raise));
    return [...new Set(amounts)].sort((a, b) => a - b);
  }
  return BID_RAISES.map((raise) => lot.current_price + raise);
}

function bidDisabledReason(
  state: AuctionState,
  teamId: number,
  me: AuctionState["teams"][number] | undefined,
): string | null {
  if (state.status === "pending") {
    return "Waiting for the host to start the auction.";
  }
  if (state.status === "paused") {
    const hostPaused =
      state.pause_ends_at == null && state.paused_by_team_id == null;
    return hostPaused
      ? "Auction paused by host — waiting for resume."
      : "Auction paused — resume or wait for auto-resume.";
  }
  if (state.current_lot && isRevealLot(state.current_lot)) {
    return "Lot just settled — next player coming up.";
  }
  if (state.status === "completed") {
    return "Auction finished.";
  }
  if (!state.current_lot || state.current_lot.status !== "open") {
    return "No player on the block right now.";
  }
  if (!me) {
    return "Team not found in this auction.";
  }
  if (!me.can_bid) {
    if (me.squad_count >= state.max_squad_size) {
      return "Your squad is full.";
    }
    return "Not enough budget for the minimum bid.";
  }
  if (state.current_lot.leading_team_id === teamId) {
    return "You are already the highest bidder.";
  }
  return null;
}

export function TeamConsole({
  auctionId,
  teamId,
  teamKey,
}: {
  auctionId: number;
  teamId: number;
  teamKey?: string;
}) {
  const { state, connected, error } = useAuctionRoom(auctionId);
  const remainingMs = useLotCountdown(
    state?.current_lot?.ends_at,
    state?.server_time,
  );
  const pauseRemainingMs = useLotCountdown(
    state?.pause_ends_at,
    state?.server_time,
  );
  const [toast, setToast] = useState<{
    text: string;
    tone: "ok" | "err";
  } | null>(null);
  const [customBid, setCustomBid] = useState("");
  const [showCustom, setShowCustom] = useState(false);
  const [pending, startTransition] = useTransition();
  const [outbidNotice, setOutbidNotice] = useState<string | null>(null);
  const prevLeadRef = useRef<number | null | undefined>(undefined);
  const prevLotIdRef = useRef<number | null>(null);

  const lot = state?.current_lot ?? null;

  useEffect(() => {
    if (!state || !lot || lot.status !== "open") {
      prevLeadRef.current = lot?.leading_team_id;
      prevLotIdRef.current = lot?.id ?? null;
      return;
    }
    if (prevLotIdRef.current !== lot.id) {
      prevLotIdRef.current = lot.id;
      prevLeadRef.current = lot.leading_team_id;
      setOutbidNotice(null);
      return;
    }
    const prev = prevLeadRef.current;
    const next = lot.leading_team_id;
    if (prev === teamId && next != null && next !== teamId) {
      const name =
        state.teams.find((t) => t.id === next)?.name ?? "Another team";
      setOutbidNotice(
        `Outbid by ${name} at ${formatUnits(lot.current_price)}`,
      );
    } else if (next === teamId) {
      setOutbidNotice(null);
    }
    prevLeadRef.current = next;
  }, [lot, teamId, state]);

  const minBid = useMemo(
    () => (state ? minimumBid(state) : 0),
    [state],
  );
  const raises = useMemo(
    () => (state ? bidAmounts(state).filter((amount) => amount >= minBid) : []),
    [state, minBid],
  );

  if (error && !state) {
    return <p className="text-[var(--danger)]">{error}</p>;
  }
  if (!state) {
    return <p className="text-[var(--muted)]">Connecting to auction room…</p>;
  }

  const me = state.teams.find((t) => t.id === teamId);
  const leading = lot?.leading_team_id
    ? state.teams.find((t) => t.id === lot.leading_team_id)
    : null;
  const pausedBy = state.paused_by_team_id
    ? state.teams.find((t) => t.id === state.paused_by_team_id)
    : null;
  const disabledReason = bidDisabledReason(state, teamId, me);
  const canBid = disabledReason === null;
  const iAmLeading = lot?.leading_team_id === teamId;

  const canPause =
    state.status === "live" &&
    !!lot &&
    lot.status === "open" &&
    (me?.pause_uses_remaining ?? 0) > 0;
  const canResume =
    state.status === "paused" && state.pause_ends_at != null;
  const hostPaused =
    state.status === "paused" &&
    state.pause_ends_at == null &&
    state.paused_by_team_id == null;
  const revealing = isRevealLot(lot);
  const timerUrgent =
    state.status === "live" && remainingMs > 0 && remainingMs <= 5000;
  const timerLabel = hostPaused
    ? "—"
    : state.status === "paused"
      ? secondsLabel(pauseRemainingMs)
      : lot?.ends_at
        ? secondsLabel(remainingMs)
        : "—";
  const timerCaption = hostPaused
    ? "Host pause"
    : state.status === "paused"
      ? "Resumes in"
      : "Timer";

  function submitBid(amount?: number) {
    startTransition(async () => {
      try {
        await placeBid(auctionId, amount, teamKey);
        setToast({
          text: `Bid locked at ${formatUnits(amount ?? minBid)}`,
          tone: "ok",
        });
        setCustomBid("");
      } catch (err) {
        setToast({
          text: err instanceof ApiError ? err.message : "Bid failed",
          tone: "err",
        });
      }
    });
  }

  return (
    <div className="space-y-5">
      {revealing && lot && <LotRevealOverlay state={state} lot={lot} />}
      <div className="sticky top-0 z-20 -mx-4 border-b border-[var(--line)] bg-[var(--pitch-deep)]/95 px-4 py-3 backdrop-blur md:-mx-8 md:px-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-[10px] uppercase tracking-[0.28em] text-[var(--accent)]">
              {me?.short_code ?? "Team"} · {state.tournament_name}
            </p>
            {me && (
              <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm">
                <span>
                  <span className="text-[var(--muted)]">Purse </span>
                  <span className="font-semibold text-[var(--accent)]">
                    {formatUnits(me.budget_remaining)}
                  </span>
                  <span className="text-[var(--muted)]">
                    {" "}
                    / {formatUnits(me.budget_total)}
                  </span>
                </span>
                <span>
                  <span className="text-[var(--muted)]">Squad </span>
                  <span className="text-[var(--cream)]">
                    {me.squad_count}/{state.max_squad_size}
                  </span>
                  <span className="text-[var(--muted)]">
                    {" "}
                    · need {me.slots_remaining}
                  </span>
                </span>
                <span className="text-[var(--muted)]">
                  Pauses {me.pause_uses_remaining}
                </span>
              </div>
            )}
          </div>
          <div className="flex items-center gap-2 text-xs">
            {!connected && (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[var(--danger)]/40 px-2.5 py-1 text-[var(--danger)]">
                <span className="h-1.5 w-1.5 rounded-full bg-[var(--danger)]" />
                Reconnecting
              </span>
            )}
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 ${
                state.status === "live"
                  ? "border-[var(--success)]/40 text-[var(--success)]"
                  : state.status === "paused"
                    ? "border-[var(--accent)]/40 text-[var(--accent)]"
                    : "border-[var(--line)] text-[var(--muted)]"
              }`}
            >
              {connected && state.status === "live" && (
                <span className="h-1.5 w-1.5 rounded-full bg-[var(--success)]" />
              )}
              {formatAuctionStatus(state.status)}
            </span>
            <Link
              href={`/auctions/${auctionId}/scoreboard?teamId=${teamId}`}
              className="rounded-full border border-[var(--line)] px-2.5 py-1 text-[var(--muted)] transition hover:border-[var(--accent)] hover:text-[var(--cream)]"
            >
              Scoreboard
            </Link>
          </div>
        </div>
      </div>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.55fr)_minmax(17rem,0.9fr)]">
        <div className="space-y-4">
          {lot ? (
            <section
              key={lot.id}
              className="lot-stage overflow-hidden rounded-2xl border border-[var(--line)] bg-[var(--panel)]"
            >
              <div className="border-b border-[var(--line)] bg-[var(--panel-deep)]/50 px-5 py-4 md:px-8 md:py-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="text-xs uppercase tracking-[0.25em] text-[var(--muted)]">
                      On the block · #{lot.sequence}
                    </p>
                    <h2 className="mt-1 font-display text-4xl leading-none text-[var(--cream)] md:text-6xl">
                      {lot.player.name}
                    </h2>
                    <div className="mt-3 flex flex-wrap gap-2 text-xs">
                      <span className="rounded-full border border-[var(--line)] px-2.5 py-1 text-[var(--cream)]">
                        {formatRole(lot.player.role)}
                      </span>
                      {lot.player.squad_name && (
                        <span className="rounded-full border border-[var(--line)] px-2.5 py-1 text-[var(--muted)]">
                          {lot.player.squad_name}
                        </span>
                      )}
                      {lot.player.nationality && (
                        <span className="rounded-full border border-[var(--line)] px-2.5 py-1 text-[var(--muted)]">
                          {lot.player.nationality}
                        </span>
                      )}
                    </div>
                  </div>
                  <div
                    className={`min-w-28 rounded-xl border px-4 py-3 text-center ${
                      state.status === "paused"
                        ? "border-[var(--accent)]/40 bg-[var(--accent)]/10"
                        : "border-[var(--line)] bg-black/20"
                    }`}
                  >
                    <p className="text-[10px] uppercase tracking-[0.22em] text-[var(--muted)]">
                      {timerCaption}
                    </p>
                    <p
                      className={`mt-1 font-display text-4xl md:text-5xl ${
                        timerUrgent ? "timer-urgent" : "text-[var(--accent)]"
                      }`}
                    >
                      {timerLabel}
                    </p>
                  </div>
                </div>
              </div>

              <div className="space-y-5 px-5 py-5 md:px-8 md:py-6">
                <div className="flex flex-wrap items-end justify-between gap-4">
                  <div>
                    <p className="text-xs uppercase tracking-[0.2em] text-[var(--muted)]">
                      Current bid
                    </p>
                    <p className="font-display text-5xl text-[var(--accent)] md:text-6xl">
                      {formatUnits(lot.current_price)}
                    </p>
                    <p
                      className={`mt-2 text-sm ${
                        iAmLeading
                          ? "text-[var(--success)]"
                          : "text-[var(--cream)]"
                      }`}
                    >
                      {iAmLeading
                        ? "You are leading this lot"
                        : leading
                          ? `Leading: ${leading.name}`
                          : "No bids yet — open at base"}
                    </p>
                  </div>
                  {state.status === "paused" && (
                    <p className="max-w-xs text-sm text-[var(--muted)]">
                      {hostPaused
                        ? "Paused by host — waiting for resume"
                        : pausedBy
                          ? `Paused by ${pausedBy.short_code}`
                          : "Paused"}
                      {!hostPaused && state.lot_seconds_remaining != null
                        ? ` · lot clock returns with ${state.lot_seconds_remaining}s`
                        : hostPaused && state.lot_seconds_remaining != null
                          ? ` · ${state.lot_seconds_remaining}s left on lot when resumed`
                          : ""}
                    </p>
                  )}
                </div>

                {outbidNotice && !iAmLeading && lot.status === "open" && (
                  <p
                    role="status"
                    className="rounded-xl border border-[var(--danger)]/40 bg-[var(--danger)]/10 px-4 py-3 text-sm text-[var(--cream)]"
                  >
                    {outbidNotice}
                  </p>
                )}

                <RecentBidsList
                  bids={lot.recent_bids}
                  highlightTeamId={teamId}
                  emptyLabel="No bids yet — be the first."
                />

                <div className="bid-rail">
                  {raises.map((amount, index) => {
                    const raiseLabel =
                      lot.leading_team_id == null
                        ? index === 0
                          ? "Open at"
                          : "Bid"
                        : index === 0
                          ? "Min raise"
                          : `+${amount - lot.current_price}L`;
                    return (
                      <button
                        key={amount}
                        type="button"
                        disabled={pending || !canBid}
                        onClick={() => submitBid(amount)}
                        className={`rounded-xl px-3 py-4 text-center transition disabled:cursor-not-allowed disabled:opacity-40 ${
                          index === 0
                            ? "bg-[var(--accent)] text-[var(--ink)] hover:brightness-110"
                            : "border border-[var(--line)] bg-[var(--panel-deep)] text-[var(--cream)] hover:border-[var(--accent)]"
                        }`}
                      >
                        <span className="block text-[10px] uppercase tracking-[0.18em] opacity-70">
                          {raiseLabel}
                        </span>
                        <span className="mt-1 block font-display text-3xl">
                          {formatUnits(amount)}
                        </span>
                      </button>
                    );
                  })}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {canPause && (
                    <Button
                      variant="ghost"
                      disabled={pending}
                      onClick={() =>
                        startTransition(async () => {
                          try {
                            await pauseAuction(
                              auctionId,
                              teamKey ? teamKey : {},
                            );
                            setToast({
                              text: "Paused for up to 30s",
                              tone: "ok",
                            });
                          } catch (err) {
                            setToast({
                              text:
                                err instanceof ApiError
                                  ? err.message
                                  : "Pause failed",
                              tone: "err",
                            });
                          }
                        })
                      }
                    >
                      Pause ({me?.pause_uses_remaining})
                    </Button>
                  )}
                  {canResume && (
                    <Button
                      disabled={pending}
                      onClick={() =>
                        startTransition(async () => {
                          try {
                            await resumeAuction(
                              auctionId,
                              teamKey ? { teamKey } : {},
                            );
                            setToast({
                              text: "Auction resumed",
                              tone: "ok",
                            });
                          } catch (err) {
                            setToast({
                              text:
                                err instanceof ApiError
                                  ? err.message
                                  : "Resume failed",
                              tone: "err",
                            });
                          }
                        })
                      }
                    >
                      Resume now
                    </Button>
                  )}
                  {canBid && (
                    <button
                      type="button"
                      className="text-sm text-[var(--muted)] underline-offset-2 hover:text-[var(--cream)] hover:underline"
                      onClick={() => setShowCustom((v) => !v)}
                    >
                      {showCustom ? "Hide custom bid" : "Custom amount"}
                    </button>
                  )}
                </div>

                {canBid && showCustom && (
                  <form
                    className="flex max-w-sm flex-wrap items-center gap-2"
                    onSubmit={(event) => {
                      event.preventDefault();
                      const amount = Number(customBid);
                      if (!Number.isFinite(amount) || amount <= 0) return;
                      submitBid(amount);
                    }}
                  >
                    <Input
                      type="number"
                      min={minBid}
                      step={1}
                      value={customBid}
                      onChange={(e) => setCustomBid(e.target.value)}
                      placeholder={`Min ${minBid}`}
                      aria-label="Custom bid in lakhs"
                    />
                    <Button
                      type="submit"
                      variant="secondary"
                      disabled={pending || !customBid}
                    >
                      Place
                    </Button>
                  </form>
                )}

                {disabledReason && (
                  <p className="text-sm text-[var(--muted)]">{disabledReason}</p>
                )}
                {toast && (
                  <p
                    className={`text-sm ${
                      toast.tone === "ok"
                        ? "text-[var(--success)]"
                        : "text-[var(--danger)]"
                    }`}
                  >
                    {toast.text}
                  </p>
                )}
              </div>
            </section>
          ) : (
            <section className="rounded-2xl border border-[var(--line)] bg-[var(--panel)] px-6 py-16 text-center">
              <p className="font-display text-3xl text-[var(--cream)]">
                {state.status === "pending"
                  ? "Waiting for host to start"
                  : state.status === "completed"
                    ? "Auction complete"
                    : "Between lots…"}
              </p>
              <p className="mt-2 text-sm text-[var(--muted)]">
                {state.status === "pending"
                  ? "Stay on this screen — bidding opens when the host starts."
                  : state.status === "completed"
                    ? state.can_reauction_unsold
                      ? `${state.unsold_count} players went unsold. Host can start another round — or open the scoreboard for sold/unsold lists.`
                      : "All players have been through the auction. Open the scoreboard for sold/unsold lists and final standings."
                    : "Stay on this screen — the next player will appear automatically."}
              </p>
              {state.status === "completed" && (
                <Link
                  href={`/auctions/${auctionId}/scoreboard?teamId=${teamId}`}
                  className="mt-6 inline-flex rounded-md bg-[var(--accent)] px-5 py-3 text-sm font-semibold text-[var(--ink)]"
                >
                  View scoreboard
                </Link>
              )}
            </section>
          )}
        </div>

        <TeamRosters state={state} highlightTeamId={teamId} />
      </div>
    </div>
  );
}
