"use client";

import { PlayerPhoto } from "@/features/auction/components/PlayerPhoto";
import { PlayerCareerStatsLine } from "@/features/auction/components/PlayerCareerStatsLine";
import Link from "next/link";
import { useEffect, useMemo, useRef, useState, useTransition } from "react";

import {
  pauseAuction,
  passLot,
  placeBid,
  resumeAuction,
} from "@/features/tournament/api";
import {
  useAuctionRoom,
} from "@/features/auction/hooks/useAuctionRoom";
import { TeamRosters } from "@/features/auction/components/TeamRosters";
import {
  AuctionSoundToggle,
  useUnlockAuctionAudio,
} from "@/features/auction/components/AuctionSoundToggle";
import { ConnectionBanner } from "@/features/auction/components/ConnectionBanner";
import {
  LiveReactionsLayer,
  ReactionBar,
} from "@/features/auction/components/LiveReactions";
import {
  isRevealLot,
  LotRevealOverlay,
} from "@/features/auction/components/LotRevealOverlay";
import { LotCountdownDisplay } from "@/features/auction/components/LotCountdownDisplay";
import { RecentBidsList } from "@/features/auction/components/RecentBidsList";
import { CaptainPicker } from "@/features/auction/components/CaptainPicker";
import { LeagueTheme } from "@/features/auction/components/LeagueTheme";
import { UpNextStrip } from "@/features/auction/components/UpNextStrip";
import { VoiceChatDockLazy as VoiceChatDock } from "@/features/auction/components/VoiceChatDockLazy";
import { AuctionChatPanel } from "@/features/auction/components/AuctionChatPanel";
import { ApiError } from "@/lib/api/client";
import type { AuctionState } from "@/lib/api/types";
import {
  formatRole,
  formatUnits,
  formatAuctionStatus,
} from "@/shared/lib/format";
import { Button } from "@/shared/ui/Button";
import { Input } from "@/shared/ui/Input";

function minimumBid(state: AuctionState): number {
  const lot = state.current_lot;
  if (!lot) return 0;
  if (lot.leading_team_id == null) return lot.opening_price;
  return lot.current_price + state.bid_increment;
}

// Quick-bid steps in multiples of the host's increment, so the buttons stay
// valid for any increment (a fixed +1/+5/+10 breaks at, say, a 20L increment).
const OPENING_STEPS = [0, 4, 9] as const;
const RAISE_STEPS = [1, 5, 10] as const;

function bidAmounts(state: AuctionState, maxBid?: number | null): number[] {
  const lot = state.current_lot;
  if (!lot) return [];
  const step = state.bid_increment;
  let amounts: number[];
  if (lot.leading_team_id == null) {
    amounts = OPENING_STEPS.map((n) => lot.opening_price + n * step);
  } else {
    amounts = RAISE_STEPS.map((n) => lot.current_price + n * step);
  }
  if (maxBid != null) {
    amounts = amounts.filter((amount) => amount <= maxBid);
  }
  return amounts;
}

function bidDisabledReason(
  state: AuctionState,
  teamId: number,
  me: AuctionState["teams"][number] | undefined,
  connected: boolean,
): string | null {
  if (!connected) {
    return "You’re disconnected — wait until the live feed reconnects before bidding.";
  }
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
    return state.unsold_count > 0 && !state.can_reauction_unsold
      ? "Auction finished — all squads are full."
      : "Auction finished.";
  }
  if (!state.current_lot || state.current_lot.status !== "open") {
    return "No player on the block right now.";
  }
  if (!me) {
    return "Team not found in this auction.";
  }
  if (me.squad_count >= state.max_squad_size) {
    return "Your squad is full.";
  }
  if (state.current_lot.leading_team_id === teamId) {
    return "You are already the highest bidder.";
  }
  const min = minimumBid(state);
  if (!me.can_bid || (me.max_bid != null && min > me.max_bid)) {
    const reserve = state.reserve_per_slot ?? 1;
    const keepSlots = Math.max(0, me.slots_remaining - 1);
    if (keepSlots > 0) {
      return `Must keep ${keepSlots * reserve}L for ${keepSlots} more squad slot${keepSlots === 1 ? "" : "s"} (base ${reserve}L each). Max bid ${me.max_bid ?? 0}L.`;
    }
    return "Not enough budget for the minimum bid.";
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
  const {
    state,
    connected,
    connection,
    reconnectedAt,
    reactions,
    messages,
    sendReaction,
    sendChat,
    sendVoice,
    attachVoiceHandler,
    error,
    reconnectNow,
  } = useAuctionRoom(auctionId);
  useUnlockAuctionAudio();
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
    if (!toast) return;
    const id = window.setTimeout(() => setToast(null), 3500);
    return () => window.clearTimeout(id);
  }, [toast]);

  useEffect(() => {
    setToast(null);
  }, [lot?.id]);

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
  const myMaxBid = state?.teams.find((t) => t.id === teamId)?.max_bid;
  const raises = useMemo(
    () =>
      state
        ? bidAmounts(state, myMaxBid).filter((amount) => amount >= minBid)
        : [],
    [state, minBid, myMaxBid],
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
  const disabledReason = bidDisabledReason(state, teamId, me, connected);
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
  const showPauseTimer = state.status === "paused" && !hostPaused;
  const showLotTimer =
    !hostPaused && state.status !== "paused" && !!lot?.ends_at;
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
    <LeagueTheme theme={state.theme}>
    <div className="space-y-5">
      <LiveReactionsLayer reactions={reactions} />
      {revealing && lot && <LotRevealOverlay state={state} lot={lot} />}
      <ConnectionBanner
        connection={connection}
        reconnectedAt={reconnectedAt}
        onRetry={reconnectNow}
      />
      <div className="sticky top-0 z-20 -mx-4 border-b border-[var(--line)] bg-[var(--pitch-deep)]/90 px-4 py-3 backdrop-blur-md md:-mx-8 md:px-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs uppercase tracking-[0.28em] text-[var(--accent)]">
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
                {me.max_bid != null && lot?.status === "open" && (
                  <span>
                    <span className="text-[var(--muted)]">Max bid </span>
                    <span className="text-[var(--cream)]">
                      {formatUnits(me.max_bid)}
                    </span>
                    <span className="text-[var(--muted)]">
                      {" "}
                      · reserve {(state.reserve_per_slot ?? 1) *
                        Math.max(0, me.slots_remaining - 1)}
                      L
                    </span>
                  </span>
                )}
                <span className="text-[var(--muted)]">
                  Pauses {me.pause_uses_remaining}
                </span>
              </div>
            )}
          </div>
          <div className="flex items-center gap-2 text-xs">
            <ReactionBar connected={connected} onReact={sendReaction} />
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
            <AuctionSoundToggle />
            <VoiceChatDock
              sendVoice={sendVoice}
              attachVoiceHandler={attachVoiceHandler}
              displayName={me?.name}
            />
            <Link
              href={`/auctions/${auctionId}/scoreboard?teamId=${teamId}`}
              className="rounded-full border border-[var(--line)] px-2.5 py-1 text-[var(--muted)] transition hover:border-[var(--accent)] hover:text-[var(--cream)]"
            >
              Scoreboard
            </Link>
          </div>
        </div>
      </div>

      <AuctionChatPanel
        connected={connected}
        messages={messages}
        senderName={me?.name ?? "Team"}
        onSend={sendChat}
      />

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.55fr)_minmax(17rem,0.9fr)]">
        <div className="space-y-4">
          {lot ? (
            <section
              key={lot.id}
              className="lot-stage overflow-hidden rounded-2xl border border-[var(--line)] bg-[var(--panel)]"
            >
              <div className="border-b border-[var(--line)] bg-[var(--panel-deep)]/50 px-5 py-4 md:px-8 md:py-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex min-w-0 basis-full flex-col items-start gap-3 sm:flex-1 sm:basis-0 sm:flex-row sm:items-center sm:gap-4">
                  <PlayerPhoto name={lot.player.name} theme={state.theme} />
                  <div>
                    <p className="text-xs uppercase tracking-[0.25em] text-[var(--muted)]">
                      On the block · #{lot.sequence}
                    </p>
                    <h2 className="mt-1 font-display text-4xl leading-none text-[var(--cream)] [overflow-wrap:anywhere] md:text-6xl">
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
                    <PlayerCareerStatsLine playerId={lot.player.id} />
                  </div>
                  </div>
                  <div
                    className={`min-w-28 rounded-xl border px-4 py-3 text-center ${
                      state.status === "paused"
                        ? "border-[var(--accent)]/40 bg-[var(--accent)]/10"
                        : "border-[var(--line)] bg-black/20"
                    }`}
                  >
                    <p className="text-xs uppercase tracking-[0.22em] text-[var(--muted)]">
                      {timerCaption}
                    </p>
                    {hostPaused ? (
                      <p className="mt-1 font-display text-4xl text-[var(--accent)] md:text-5xl">
                        —
                      </p>
                    ) : showPauseTimer ? (
                      <LotCountdownDisplay
                        endsAt={state.pause_ends_at}
                        serverTime={state.server_time}
                        className="mt-1 font-display text-4xl md:text-5xl"
                      />
                    ) : showLotTimer ? (
                      <LotCountdownDisplay
                        endsAt={lot?.ends_at}
                        serverTime={state.server_time}
                        urgentWhenLive={state.status === "live"}
                        className="mt-1 font-display text-4xl md:text-5xl"
                      />
                    ) : (
                      <p className="mt-1 font-display text-4xl text-[var(--accent)] md:text-5xl">
                        —
                      </p>
                    )}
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
                        <span className="block text-xs uppercase tracking-[0.18em] opacity-70">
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
                  {connected &&
                    state.status === "live" &&
                    lot.status === "open" &&
                    lot.leading_team_id == null &&
                    me?.can_bid && (
                      <Button
                        variant="secondary"
                        disabled={
                          pending || lot.passed_team_ids?.includes(teamId)
                        }
                        onClick={() =>
                          startTransition(async () => {
                            try {
                              await passLot(auctionId, teamKey);
                            } catch (err) {
                              setToast({
                                text:
                                  err instanceof ApiError
                                    ? err.message
                                    : "Pass failed",
                                tone: "err",
                              });
                            }
                          })
                        }
                      >
                        {lot.passed_team_ids?.includes(teamId)
                          ? "Passed"
                          : "Pass"}{" "}
                        ({lot.passed_team_ids?.length ?? 0}/
                        {state.teams.filter((t) => t.can_bid).length})
                      </Button>
                    )}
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
                      max={me?.max_bid ?? undefined}
                      step={1}
                      value={customBid}
                      onChange={(e) => setCustomBid(e.target.value)}
                      placeholder={
                        me?.max_bid != null
                          ? `Min ${minBid} · max ${me.max_bid}`
                          : `Min ${minBid}`
                      }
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
          <UpNextStrip state={state} />
          {me && me.players.length > 0 && (
            <CaptainPicker
              auctionId={auctionId}
              teamKey={teamKey}
              players={me.players}
              captainPlayerId={me.captain_player_id}
              viceCaptainPlayerId={me.vice_captain_player_id}
            />
          )}
        </div>

        <TeamRosters state={state} highlightTeamId={teamId} />
      </div>
    </div>
    </LeagueTheme>
  );
}
