"use client";

import { useCallback, useEffect, useState, useTransition } from "react";

import {
  getPointsStandings,
  importMatchPoints,
} from "@/features/auction/api/points";
import { ApiError } from "@/lib/api/client";
import type { PointsStandings } from "@/lib/api/types";
import { formatRole } from "@/shared/lib/format";
import { Button } from "@/shared/ui/Button";
import { readHostKey } from "@/features/tournament/components/CreateTournamentForm";

export function PointsBoard({
  auctionId,
  tournamentId,
  highlightTeamId,
}: {
  auctionId: number;
  tournamentId: number;
  highlightTeamId?: number;
}) {
  const [data, setData] = useState<PointsStandings | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [importNote, setImportNote] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();
  const hostKey = readHostKey(tournamentId);

  const reload = useCallback(() => {
    startTransition(async () => {
      try {
        setError(null);
        setData(await getPointsStandings(auctionId));
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Could not load points");
      }
    });
  }, [auctionId]);

  useEffect(() => {
    reload();
  }, [reload]);

  function onFile(file: File | null) {
    if (!file) return;
    startTransition(async () => {
      try {
        setImportNote(null);
        setError(null);
        const result = await importMatchPoints(
          auctionId,
          file,
          hostKey ?? undefined,
        );
        const unmatched =
          result.unmatched.length > 0
            ? ` Unmatched: ${result.unmatched.slice(0, 8).join(", ")}${
                result.unmatched.length > 8 ? "…" : ""
              }.`
            : "";
        setImportNote(
          `Imported ${result.title}: ${result.matched} players, ${result.points_awarded} pts.${unmatched}`,
        );
        setData(await getPointsStandings(auctionId));
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Import failed");
      }
    });
  }

  if (error && !data) {
    return <p className="text-[var(--danger)]">{error}</p>;
  }
  if (!data) {
    return <p className="text-[var(--muted)]">Loading match points…</p>;
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-[var(--line)] bg-[var(--panel)] p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h2 className="font-display text-2xl text-[var(--cream)]">
              Match points
            </h2>
            <p className="mt-1 max-w-xl text-sm text-[var(--muted)]">
              After real matches finish, the host uploads a Cricsheet JSON file.
              Points go to the fantasy team that bought each player in the auction.
            </p>
          </div>
          {hostKey ? (
            <label className="inline-flex cursor-pointer flex-col items-stretch gap-1">
              <span className="text-[10px] uppercase tracking-[0.2em] text-[var(--muted)]">
                Host · import match
              </span>
              <input
                type="file"
                accept="application/json,.json"
                disabled={pending}
                className="max-w-[16rem] text-sm text-[var(--cream)] file:mr-3 file:rounded-md file:border-0 file:bg-[var(--accent)] file:px-3 file:py-1.5 file:text-sm file:font-semibold file:text-[var(--ink)]"
                onChange={(e) => {
                  onFile(e.target.files?.[0] ?? null);
                  e.target.value = "";
                }}
              />
            </label>
          ) : (
            <p className="max-w-xs text-xs text-[var(--muted)]">
              Sign in as the host (or open the host console once) to upload match
              files. Anyone can view the table.
            </p>
          )}
        </div>
        {importNote && (
          <p className="mt-3 text-sm text-[var(--success)]">{importNote}</p>
        )}
        {error && <p className="mt-3 text-sm text-[var(--danger)]">{error}</p>}
        {data.matches.length > 0 && (
          <ul className="mt-4 flex flex-wrap gap-2 text-xs text-[var(--muted)]">
            {data.matches.map((match) => (
              <li
                key={match.id}
                className="rounded-full border border-[var(--line)] px-3 py-1"
              >
                {match.title} · {match.points} pts
              </li>
            ))}
          </ul>
        )}
        <Button
          type="button"
          variant="ghost"
          className="mt-3"
          disabled={pending}
          onClick={reload}
        >
          Refresh
        </Button>
      </section>

      {data.matches.length === 0 ? (
        <p className="text-[var(--muted)]">
          No matches imported yet. Download finished-match JSON from{" "}
          <a
            href="https://cricsheet.org/downloads/"
            target="_blank"
            rel="noreferrer"
            className="text-[var(--accent)] underline"
          >
            cricsheet.org
          </a>
          , then upload here.
        </p>
      ) : (
        <div className="overflow-hidden rounded-2xl border border-[var(--line)]">
          <table className="w-full text-left text-sm">
            <thead className="bg-[var(--panel)] text-[var(--muted)]">
              <tr>
                <th className="px-4 py-3 font-medium">#</th>
                <th className="px-4 py-3 font-medium">Team</th>
                <th className="px-4 py-3 font-medium">Points</th>
                <th className="hidden px-4 py-3 font-medium md:table-cell">
                  Top scorers
                </th>
              </tr>
            </thead>
            <tbody>
              {data.teams.map((team, index) => {
                const highlight = team.team_id === highlightTeamId;
                const top = team.players
                  .filter((p) => p.points > 0)
                  .slice(0, 3)
                  .map((p) => `${p.name} ${p.points}`)
                  .join(" · ");
                return (
                  <tr
                    key={team.team_id}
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
                    <td className="px-4 py-3 text-lg font-semibold text-[var(--cream)]">
                      {team.points}
                    </td>
                    <td className="hidden px-4 py-3 text-[var(--muted)] md:table-cell">
                      {top || "—"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {data.matches.length > 0 && (
        <div className="grid gap-4 lg:grid-cols-2">
          {data.teams.map((team) => (
            <article
              key={team.team_id}
              className={`rounded-2xl border px-4 py-4 ${
                team.team_id === highlightTeamId
                  ? "border-[var(--accent)]/50 bg-[var(--accent)]/5"
                  : "border-[var(--line)] bg-[var(--panel-deep)]"
              }`}
            >
              <header className="flex items-baseline justify-between gap-2">
                <h3 className="font-display text-xl text-[var(--cream)]">
                  {team.name}
                </h3>
                <p className="text-sm text-[var(--accent)]">{team.points} pts</p>
              </header>
              <ul className="mt-3 space-y-1.5 text-sm">
                {team.players.map((player) => (
                  <li
                    key={player.player_id}
                    className="flex items-center justify-between gap-2 text-[var(--muted)]"
                  >
                    <span>
                      <span className="text-[var(--cream)]">{player.name}</span>
                      {player.leadership === "C" && (
                        <span className="ml-1.5 rounded bg-[var(--accent)]/20 px-1 py-0.5 text-[10px] font-semibold text-[var(--accent)]">
                          C ×3
                        </span>
                      )}
                      {player.leadership === "VC" && (
                        <span className="ml-1.5 rounded bg-[var(--line)] px-1 py-0.5 text-[10px] font-semibold text-[var(--cream)]">
                          VC ×2
                        </span>
                      )}
                      <span className="ml-2 text-xs">
                        {formatRole(player.role)}
                      </span>
                    </span>
                    <span className="tabular-nums text-[var(--cream)]">
                      {player.points}
                      {player.base_points != null &&
                        player.base_points !== player.points && (
                          <span className="ml-1 text-xs text-[var(--muted)]">
                            ({player.base_points})
                          </span>
                        )}
                    </span>
                  </li>
                ))}
              </ul>
            </article>
          ))}
        </div>
      )}

      <details className="text-sm text-[var(--muted)]">
        <summary className="cursor-pointer text-[var(--cream)]">
          Scoring rules (CricBattle-style)
        </summary>
        <p className="mt-2">
          Captain ×{data.rules.captain_multiplier ?? 3}, vice-captain ×
          {data.rules.vice_captain_multiplier ?? 2}, man of the match +
          {data.rules.man_of_the_match ?? 40}. Also includes strike-rate and
          economy bands. Full list on the how-to page.
        </p>
        <ul className="mt-2 grid gap-1 sm:grid-cols-2">
          {Object.entries(data.rules).map(([key, value]) => (
            <li key={key}>
              {key.replaceAll("_", " ")}: <strong>{value}</strong>
            </li>
          ))}
        </ul>
        <p className="mt-2">
          Full guide:{" "}
          <a href="/how-to#points" className="text-[var(--accent)] underline">
            How to → Match points
          </a>
        </p>
      </details>
    </div>
  );
}
