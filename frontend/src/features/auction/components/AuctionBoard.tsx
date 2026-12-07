"use client";

import { PlayerPhoto } from "@/features/auction/components/PlayerPhoto";
import { PlayerCareerStatsLine } from "@/features/auction/components/PlayerCareerStatsLine";
import Link from "next/link";
import type { ReactNode } from "react";

import { useAuctionRoom } from "@/features/auction/hooks/useAuctionRoom";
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
import { LeagueTheme } from "@/features/auction/components/LeagueTheme";
import { UpNextStrip } from "@/features/auction/components/UpNextStrip";
import { VoiceChatDockLazy as VoiceChatDock } from "@/features/auction/components/VoiceChatDockLazy";
import { AuctionChatPanel } from "@/features/auction/components/AuctionChatPanel";
import { formatRole, formatUnits, formatAuctionStatus } from "@/shared/lib/format";
import type { AuctionState } from "@/lib/api/types";

export function AuctionBoard({
  auctionId,
  accentLabel,
  footer,
  showReactionBar = true,
  chatSenderName,
}: {
  auctionId: number;
  accentLabel: string;
  footer?: (state: AuctionState) => ReactNode;
  /** Spectators / display can send; set false for quieter operator layouts if needed */
  showReactionBar?: boolean;
  /** Name shown on chat messages from this screen */
  chatSenderName?: string;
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

  if (error && !state) {
    return <p className="text-[var(--danger)]">{error}</p>;
  }
  if (!state) {
    return <p className="text-[var(--muted)]">Connecting to auction room…</p>;
  }

  const lot = state.current_lot;
  const leading = lot?.leading_team_id
    ? state.teams.find((t) => t.id === lot.leading_team_id)
    : null;
  const pausedBy = state.paused_by_team_id
    ? state.teams.find((t) => t.id === state.paused_by_team_id)
    : null;
  const hostPaused =
    state.status === "paused" &&
    state.pause_ends_at == null &&
    state.paused_by_team_id == null;
  const revealing = isRevealLot(lot);
  const showPauseTimer = state.status === "paused" && !hostPaused;
  const showLotTimer =
    !hostPaused && state.status !== "paused" && !!lot?.ends_at;

  return (
    <LeagueTheme theme={state.theme}>
    <div className="space-y-6">
      <LiveReactionsLayer reactions={reactions} />
      {revealing && lot && <LotRevealOverlay state={state} lot={lot} />}
      <ConnectionBanner
        connection={connection}
        reconnectedAt={reconnectedAt}
        onRetry={reconnectNow}
      />
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-[0.28em] text-[var(--accent)]">
            {accentLabel}
            {state.theme === "bbl" ? " · BBL night" : ""}
          </p>
          <h1 className="mt-1 font-display text-4xl tracking-wide text-[var(--cream)] md:text-5xl">
            {state.tournament_name}
          </h1>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          {showReactionBar && (
            <ReactionBar connected={connected} onReact={sendReaction} />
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
          <span className="rounded-full border border-[var(--line)] px-2.5 py-1 text-[var(--muted)]">
            {state.sold_count} sold · {state.queued_remaining} left
            {state.unsold_count ? ` · ${state.unsold_count} unsold` : ""}
          </span>
          <AuctionSoundToggle />
          <VoiceChatDock
            sendVoice={sendVoice}
            attachVoiceHandler={attachVoiceHandler}
          />
          <Link
            href={`/auctions/${auctionId}/scoreboard`}
            className="rounded-full border border-[var(--line)] px-2.5 py-1 text-[var(--muted)] transition hover:border-[var(--accent)] hover:text-[var(--cream)]"
          >
            Scoreboard
          </Link>
        </div>
      </header>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.55fr)_minmax(17rem,0.9fr)]">
        <div className="space-y-4">
          {lot ? (
            <section
              key={lot.id}
              className="lot-stage overflow-hidden rounded-2xl border border-[var(--line)] bg-[var(--panel)]"
            >
              <div className="border-b border-[var(--line)] bg-[var(--panel-deep)]/50 px-5 py-5 md:px-8 md:py-6">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="flex min-w-0 basis-full flex-col items-start gap-3 sm:flex-1 sm:basis-0 sm:flex-row sm:items-center sm:gap-4">
                  <PlayerPhoto name={lot.player.name} theme={state.theme} />
                  <div className="min-w-0 flex-1">
                    <p className="text-xs uppercase tracking-[0.25em] text-[var(--muted)]">
                      On the block · #{lot.sequence}
                    </p>
                    <h2 className="mt-2 font-display text-4xl leading-none text-[var(--cream)] [overflow-wrap:anywhere] sm:text-5xl md:text-7xl">
                      {lot.player.name}
                    </h2>
                    <div className="mt-4 flex flex-wrap gap-2 text-xs">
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
                    className={`min-w-32 rounded-xl border px-5 py-4 text-center ${
                      state.status === "paused"
                        ? "border-[var(--accent)]/40 bg-[var(--accent)]/10"
                        : "border-[var(--line)] bg-black/20"
                    }`}
                  >
                    <p className="text-xs uppercase tracking-[0.22em] text-[var(--muted)]">
                      {hostPaused
                        ? "Host pause"
                        : state.status === "paused"
                          ? "Resumes in"
                          : "Timer"}
                    </p>
                    {hostPaused ? (
                      <p className="mt-1 font-display text-5xl text-[var(--accent)] md:text-6xl">
                        —
                      </p>
                    ) : showPauseTimer ? (
                      <LotCountdownDisplay
                        endsAt={state.pause_ends_at}
                        serverTime={state.server_time}
                        className="mt-1 font-display text-5xl md:text-6xl"
                      />
                    ) : showLotTimer ? (
                      <LotCountdownDisplay
                        endsAt={lot?.ends_at}
                        serverTime={state.server_time}
                        urgentWhenLive={state.status === "live"}
                        className="mt-1 font-display text-5xl md:text-6xl"
                      />
                    ) : (
                      <p className="mt-1 font-display text-5xl text-[var(--accent)] md:text-6xl">
                        —
                      </p>
                    )}
                    {state.status === "paused" && (
                      <p className="mt-2 text-xs text-[var(--muted)]">
                        {hostPaused
                          ? "Waiting for host to resume"
                          : pausedBy
                            ? `By ${pausedBy.short_code}`
                            : "Paused"}
                        {state.lot_seconds_remaining != null
                          ? ` · ${state.lot_seconds_remaining}s left on lot`
                          : ""}
                      </p>
                    )}
                  </div>
                </div>
              </div>

              <div className="grid gap-6 px-5 py-5 md:grid-cols-[1.2fr_1fr] md:px-8 md:py-6">
                <div>
                  <p className="text-xs uppercase tracking-[0.2em] text-[var(--muted)]">
                    Current bid
                  </p>
                  <p className="font-display text-5xl text-[var(--accent)] md:text-6xl">
                    {formatUnits(lot.current_price)}
                  </p>
                  <p className="mt-2 text-[var(--cream)]">
                    {leading
                      ? `Leading: ${leading.name}`
                      : "Waiting for the first raise"}
                  </p>
                  <p className="mt-1 text-sm text-[var(--muted)]">
                    Base {formatUnits(lot.player.base_price)}
                  </p>
                </div>

                  <RecentBidsList bids={lot.recent_bids} />
              </div>
            </section>
          ) : (
            <section className="rounded-2xl border border-[var(--line)] bg-[var(--panel)] px-6 py-16 text-center">
              <p className="font-display text-3xl text-[var(--cream)]">
                {state.status === "completed"
                  ? "Auction complete"
                  : state.status === "pending"
                    ? "Waiting to start"
                    : "No open lot"}
              </p>
              <p className="mt-2 text-sm text-[var(--muted)]">
                {state.status === "completed"
                  ? "Final squads are in the panel on the right."
                  : state.status === "pending"
                    ? "The host will start the auction when teams are ready."
                    : "The next player will appear here automatically."}
              </p>
            </section>
          )}

          {/* Host console already has the full, editable queue in its footer. */}
          {!footer && <UpNextStrip state={state} />}
          {footer?.(state)}
        </div>

        <TeamRosters state={state} />
      </div>

      <AuctionChatPanel
        connected={connected}
        messages={messages}
        senderName={chatSenderName ?? "Spectator"}
        onSend={sendChat}
      />
    </div>
    </LeagueTheme>
  );
}
