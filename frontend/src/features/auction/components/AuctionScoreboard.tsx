"use client";

import Link from "next/link";
import { useState } from "react";

import { useAuctionRoom } from "@/features/auction/hooks/useAuctionRoom";
import { AuctionResultsLists } from "@/features/auction/components/AuctionResultsLists";
import { ConnectionBanner } from "@/features/auction/components/ConnectionBanner";
import { ExportResultsButtons } from "@/features/auction/components/ExportResultsButtons";
import { LeagueTheme } from "@/features/auction/components/LeagueTheme";
import { PointsBoard } from "@/features/auction/components/PointsBoard";
import type { AuctionState, TeamPublic } from "@/lib/api/types";
import {
  formatAuctionStatus,
  formatRole,
  formatUnits,
} from "@/shared/lib/format";

type ScoreboardTab = "auction" | "points";

function roleCounts(team: TeamPublic): Record<string, number> {
  const counts: Record<string, number> = {};
  for (const player of team.players) {
    const key = player.role.toLowerCase();
    counts[key] = (counts[key] ?? 0) + 1;
  }
  return counts;
}

function rankTeams(teams: TeamPublic[]): TeamPublic[] {
  return [...teams].sort((a, b) => {
    if (b.squad_count !== a.squad_count) return b.squad_count - a.squad_count;
    const spentA = a.budget_total - a.budget_remaining;
    const spentB = b.budget_total - b.budget_remaining;
    if (spentB !== spentA) return spentB - spentA;
    return a.name.localeCompare(b.name);
  });
}

function StandingsTable({
  state,
  highlightTeamId,
}: {
  state: AuctionState;
  highlightTeamId?: number;
}) {
  const ranked = rankTeams(state.teams);

  return (
    <div className="space-y-4">
      <div className="overflow-hidden rounded-2xl border border-[var(--line)]">
        <table className="w-full text-left text-sm">
          <thead className="bg-[var(--panel)] text-[var(--muted)]">
            <tr>
              <th className="px-4 py-3 font-medium">#</th>
              <th className="px-4 py-3 font-medium">Team</th>
              <th className="px-4 py-3 font-medium">Squad</th>
              <th className="hidden px-4 py-3 font-medium sm:table-cell">
                Spent
              </th>
              <th className="px-4 py-3 font-medium">Purse left</th>
              <th className="hidden px-4 py-3 font-medium md:table-cell">
                Roles
              </th>
            </tr>
          </thead>
          <tbody>
            {ranked.map((team, index) => {
              const spent = team.budget_total - team.budget_remaining;
              const roles = roleCounts(team);
              const highlight = team.id === highlightTeamId;
              return (
                <tr
                  key={team.id}
                  className={`border-t border-[var(--line)] ${
                    highlight
                      ? "bg-[var(--accent)]/10"
                      : "bg-[var(--panel-deep)]"
                  }`}
                >
                  <td className="px-4 py-3 font-display text-lg text-[var(--accent)]">
                    {index + 1}
                  </td>
                  <td className="px-4 py-3">
                    <span className="font-semibold text-[var(--cream)]">
                      {team.short_code}
                    </span>
                    <span className="mt-0.5 block text-[var(--muted)]">
                      {team.name}
                      {highlight ? " · You" : ""}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-[var(--cream)]">
                    {team.squad_count}/{state.max_squad_size}
                  </td>
                  <td className="hidden px-4 py-3 text-[var(--muted)] sm:table-cell">
                    {formatUnits(spent)}
                  </td>
                  <td className="px-4 py-3 text-[var(--accent)]">
                    {formatUnits(team.budget_remaining)}
                  </td>
                  <td className="hidden px-4 py-3 text-[var(--muted)] md:table-cell">
                    {(["bat", "ar", "wk", "bowl"] as const)
                      .map((role) =>
                        roles[role]
                          ? `${formatRole(role).slice(0, 1)}${roles[role]}`
                          : null,
                      )
                      .filter(Boolean)
                      .join(" · ") || "—"}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        {ranked.map((team, index) => {
          const highlight = team.id === highlightTeamId;
          const spent = team.budget_total - team.budget_remaining;
          return (
            <article
              key={team.id}
              className={`rounded-2xl border px-5 py-4 ${
                highlight
                  ? "border-[var(--accent)]/60 bg-[var(--panel)]"
                  : "border-[var(--line)] bg-[var(--panel-deep)]/80"
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="text-xs uppercase tracking-[0.2em] text-[var(--muted)]">
                    #{index + 1}
                    {highlight ? " · Your team" : ""}
                  </p>
                  <h2 className="mt-1 font-display text-2xl text-[var(--cream)]">
                    {team.short_code}{" "}
                    <span className="text-lg text-[var(--muted)]">
                      {team.name}
                    </span>
                  </h2>
                </div>
                <div className="text-right text-sm">
                  <p className="text-[var(--cream)]">
                    {team.squad_count}/{state.max_squad_size}
                  </p>
                  <p className="text-[var(--muted)]">
                    {formatUnits(spent)} spent
                  </p>
                </div>
              </div>

              {team.players.length === 0 ? (
                <p className="mt-4 text-sm text-[var(--muted)]">No buys yet</p>
              ) : (
                <ul className="mt-4 max-h-56 space-y-1.5 overflow-auto text-sm">
                  {team.players.map((player) => (
                    <li
                      key={player.id}
                      className="flex justify-between gap-2 border-t border-[var(--line)] pt-1.5"
                    >
                      <span>
                        <span className="text-[var(--cream)]">{player.name}</span>
                        <span className="text-[var(--muted)]">
                          {" "}
                          · {formatRole(player.role)}
                        </span>
                      </span>
                      <span className="shrink-0 text-[var(--accent)]">
                        {formatUnits(player.sold_price)}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </article>
          );
        })}
      </div>
    </div>
  );
}

export function AuctionScoreboard({
  auctionId,
  highlightTeamId,
  roomCode,
}: {
  auctionId: number;
  highlightTeamId?: number;
  roomCode?: string;
}) {
  const { state, connected, connection, reconnectedAt, error, reconnectNow } =
    useAuctionRoom(auctionId);
  const [tab, setTab] = useState<ScoreboardTab>("auction");

  if (error && !state) {
    return <p className="text-[var(--danger)]">{error}</p>;
  }
  if (!state) {
    return <p className="text-[var(--muted)]">Loading standings…</p>;
  }

  return (
    <LeagueTheme theme={state.theme}>
    <div className="space-y-6">
      <ConnectionBanner
        connection={connection}
        reconnectedAt={reconnectedAt}
        onRetry={reconnectNow}
      />
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-[10px] uppercase tracking-[0.28em] text-[var(--accent)]">
            Scoreboard
            {state.theme === "bbl" ? " · BBL night" : ""}
          </p>
          <h1 className="mt-1 font-display text-4xl text-[var(--cream)] md:text-5xl">
            {state.tournament_name}
          </h1>
          <p className="mt-2 text-sm text-[var(--muted)]">
            {tab === "auction"
              ? "Auction standings, sold list, and unsold pool."
              : "Fantasy points from real matches (Cricsheet import)."}
            {tab === "auction" && state.can_reauction_unsold
              ? " Host can start another unsold round from the host console."
              : ""}
          </p>
        </div>
        <div className="flex flex-col items-stretch gap-3 sm:items-end">
          <div className="flex flex-wrap items-center gap-2 text-xs sm:justify-end">
            <span
              className={`rounded-full border px-2.5 py-1 ${
                state.status === "completed"
                  ? "border-[var(--line)] text-[var(--muted)]"
                  : "border-[var(--success)]/40 text-[var(--success)]"
              }`}
            >
              {formatAuctionStatus(state.status)}
              {connected && state.status !== "completed" ? " · live" : ""}
            </span>
            <span className="rounded-full border border-[var(--line)] px-2.5 py-1 text-[var(--muted)]">
              {state.sold_count} sold · {state.queued_remaining} left
              {state.unsold_count ? ` · ${state.unsold_count} unsold` : ""}
            </span>
          </div>
          {tab === "auction" && <ExportResultsButtons state={state} />}
        </div>
      </header>

      <div className="flex flex-wrap gap-3 text-sm">
        {roomCode && (
          <Link
            href={`/rooms/${roomCode}`}
            className="text-[var(--accent)] underline"
          >
            ← Room lobby
          </Link>
        )}
        <Link
          href={`/auctions/${auctionId}/display`}
          className="text-[var(--muted)] underline hover:text-[var(--cream)]"
        >
          Display board
        </Link>
      </div>

      <div
        role="tablist"
        aria-label="Scoreboard views"
        className="flex gap-2 border-b border-[var(--line)] pb-px"
      >
        {(
          [
            ["auction", "Auction"],
            ["points", "Match points"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={tab === id}
            onClick={() => setTab(id)}
            className={`-mb-px border-b-2 px-3 py-2 text-sm transition ${
              tab === id
                ? "border-[var(--accent)] text-[var(--cream)]"
                : "border-transparent text-[var(--muted)] hover:text-[var(--cream)]"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "auction" ? (
        <>
          {state.teams.length === 0 ? (
            <p className="text-[var(--muted)]">No teams in this auction yet.</p>
          ) : (
            <StandingsTable state={state} highlightTeamId={highlightTeamId} />
          )}
          <AuctionResultsLists state={state} />
        </>
      ) : (
        <PointsBoard
          auctionId={auctionId}
          tournamentId={state.tournament_id}
          highlightTeamId={highlightTeamId}
        />
      )}
    </div>
    </LeagueTheme>
  );
}
