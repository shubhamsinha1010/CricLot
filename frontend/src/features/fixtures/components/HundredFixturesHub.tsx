"use client";

import { useEffect, useMemo, useState } from "react";

import {
  getCompetition,
  getCompetitionFixtures,
} from "@/features/catalog/api";
import type {
  CatalogCompetitionDetail,
  CatalogFixture,
  CatalogFixturesResponse,
  CatalogPlayer,
} from "@/features/catalog/types";
import {
  formatFixtureWhen,
  groupFixturesByDay,
  pickLiveAndNext,
  fixturePhase,
} from "@/features/fixtures/lib/schedule";
import type { FixtureLeague } from "@/features/fixtures/lib/leagues";
import { ApiError } from "@/lib/api/client";
import { formatRole } from "@/shared/lib/format";

type Tab = "live" | "schedule" | "squads";

function TeamButton({
  name,
  abbr,
  onSelect,
}: {
  name: string;
  abbr?: string | null;
  onSelect: (team: string) => void;
}) {
  return (
    <button
      type="button"
      onClick={() => onSelect(name)}
      className="text-left transition hover:text-[var(--accent)]"
    >
      <span className="font-display text-xl text-[var(--cream)] hover:text-[var(--accent)] md:text-2xl">
        {abbr || name}
      </span>
      <span className="mt-0.5 block text-xs text-[var(--muted)]">{name}</span>
    </button>
  );
}

function MatchCard({
  fixture,
  onSelectTeam,
  emphasize,
  timeZone,
}: {
  timeZone: string;
  fixture: CatalogFixture;
  onSelectTeam: (team: string) => void;
  emphasize?: boolean;
}) {
  const phase = fixturePhase(fixture);
  const badge =
    phase === "live"
      ? "Live"
      : phase === "completed"
        ? "Played"
        : fixture.stage !== "league"
          ? fixture.label
          : "Upcoming";

  return (
    <article
      className={`rounded-2xl border px-5 py-4 ${
        emphasize
          ? "border-[var(--accent)]/50 bg-[var(--panel)]"
          : "border-[var(--line)] bg-[var(--panel-deep)]/80"
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <span
          className={`rounded-full border px-2.5 py-1 uppercase tracking-wide ${
            phase === "live"
              ? "border-[var(--danger)]/40 text-[var(--danger)]"
              : "border-[var(--line)] text-[var(--muted)]"
          }`}
        >
          {phase === "live" && (
            <span className="mr-1.5 inline-block h-1.5 w-1.5 rounded-full bg-[var(--danger)]" />
          )}
          {badge}
        </span>
        <span className="text-[var(--muted)]">
          Match {fixture.match_number} · {formatFixtureWhen(fixture.starts_at, timeZone)}
        </span>
      </div>

      {fixture.home_team && fixture.away_team ? (
        <div className="mt-4 grid grid-cols-[1fr_auto_1fr] items-center gap-3">
          <TeamButton
            name={fixture.home_team}
            abbr={fixture.home_abbr}
            onSelect={onSelectTeam}
          />
          <span className="font-display text-lg text-[var(--muted)]">vs</span>
          <div className="justify-self-end text-right">
            <button
              type="button"
              onClick={() => onSelectTeam(fixture.away_team!)}
              className="text-right transition hover:text-[var(--accent)]"
            >
              <span className="block font-display text-xl text-[var(--cream)] hover:text-[var(--accent)] md:text-2xl">
                {fixture.away_abbr || fixture.away_team}
              </span>
              <span className="mt-0.5 block text-xs text-[var(--muted)]">
                {fixture.away_team}
              </span>
            </button>
          </div>
        </div>
      ) : (
        <p className="mt-4 font-display text-3xl text-[var(--cream)]">
          {fixture.label}
        </p>
      )}

      <p className="mt-3 text-sm text-[var(--muted)]">{fixture.venue}</p>
      <p className="mt-2 text-xs text-[var(--muted)]">
        Tap a team name to see their squad
      </p>
    </article>
  );
}

function SquadDrawer({
  teamName,
  players,
  onClose,
}: {
  teamName: string;
  players: CatalogPlayer[];
  onClose: () => void;
}) {
  const byRole = useMemo(() => {
    const order = ["bat", "ar", "wk", "bowl"];
    const groups = new Map<string, CatalogPlayer[]>();
    for (const player of players) {
      const role = player.role.toLowerCase();
      const list = groups.get(role) ?? [];
      list.push(player);
      groups.set(role, list);
    }
    return order
      .filter((role) => groups.has(role))
      .map((role) => ({ role, players: groups.get(role)! }));
  }, [players]);

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-black/50 backdrop-blur-sm">
      <button
        type="button"
        aria-label="Close squad"
        className="flex-1"
        onClick={onClose}
      />
      <aside className="flex h-full w-full max-w-md flex-col border-l border-[var(--line)] bg-[var(--pitch-deep)] shadow-2xl">
        <div className="flex items-start justify-between gap-3 border-b border-[var(--line)] px-5 py-4">
          <div>
            <p className="text-xs uppercase tracking-[0.25em] text-[var(--accent)]">
              Squad
            </p>
            <h2 className="mt-1 font-display text-3xl text-[var(--cream)]">
              {teamName}
            </h2>
            <p className="mt-1 text-sm text-[var(--muted)]">
              {players.length} players in the auction pool
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md border border-[var(--line)] px-3 py-1.5 text-sm text-[var(--muted)] hover:text-[var(--cream)]"
          >
            Close
          </button>
        </div>
        <div className="flex-1 overflow-auto px-5 py-4">
          {byRole.map(({ role, players: rolePlayers }) => (
            <section key={role} className="mb-6">
              <h3 className="text-xs uppercase tracking-[0.2em] text-[var(--muted)]">
                {formatRole(role)}
              </h3>
              <ul className="mt-2 space-y-2">
                {rolePlayers.map((player) => (
                  <li
                    key={player.external_id}
                    className="flex justify-between gap-3 border-b border-[var(--line)] pb-2 text-sm"
                  >
                    <span className="text-[var(--cream)]">{player.name}</span>
                    <span className="shrink-0 text-[var(--muted)]">
                      {player.nationality || "—"}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      </aside>
    </div>
  );
}

export function FixturesHub({
  league,
  initialFixtures,
  initialDetail,
}: {
  league: FixtureLeague;
  initialFixtures?: CatalogFixturesResponse;
  initialDetail?: CatalogCompetitionDetail;
}) {
  const [tab, setTab] = useState<Tab>("live");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(!initialFixtures || !initialDetail);
  const [fixtures, setFixtures] = useState<CatalogFixture[]>(
    initialFixtures?.fixtures ?? [],
  );
  const [title, setTitle] = useState(
    initialFixtures?.title ?? league.name,
  );
  const [players, setPlayers] = useState<CatalogPlayer[]>(
    initialDetail?.players ?? [],
  );
  const [teams, setTeams] = useState<{ name: string; abbr: string }[]>(
    initialFixtures?.teams ?? [],
  );
  const [selectedTeam, setSelectedTeam] = useState<string | null>(null);
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    if (initialFixtures && initialDetail) return;
    let cancelled = false;
    setLoading(true);
    Promise.all([
      getCompetitionFixtures(league.competitionId),
      getCompetition(league.competitionId),
    ])
      .then(([schedule, detail]) => {
        if (cancelled) return;
        setFixtures(schedule.fixtures);
        setTitle(schedule.title);
        setTeams(schedule.teams);
        setPlayers(detail.players);
        setError(null);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof ApiError ? err.message : "Failed to load fixtures",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [initialFixtures, initialDetail, league]);

  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), 60_000);
    return () => window.clearInterval(id);
  }, []);

  const { live, next, recent } = useMemo(
    () => pickLiveAndNext(fixtures, now),
    [fixtures, now],
  );
  const byDay = useMemo(
    () => groupFixturesByDay(fixtures, league.timeZone),
    [fixtures, league],);
  const teamPlayers = useMemo(() => {
    if (!selectedTeam) return [];
    return players
      .filter((p) => p.team_name === selectedTeam)
      .sort((a, b) => a.name.localeCompare(b.name));
  }, [players, selectedTeam]);

  const squadCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const player of players) {
      if (!player.team_name) continue;
      counts.set(player.team_name, (counts.get(player.team_name) ?? 0) + 1);
    }
    return counts;
  }, [players]);

  if (loading) {
    return <p className="text-[var(--muted)]">Loading {league.name} fixtures…</p>;
  }
  if (error) {
    return <p className="text-[var(--danger)]">{error}</p>;
  }

  return (
    <div className="space-y-8">
      <header className="space-y-3">
        <p className="text-xs uppercase tracking-[0.28em] text-[var(--accent)]">
          Fixtures
        </p>
        <h1 className="font-display text-4xl text-[var(--cream)] md:text-6xl">
          {title}
        </h1>
        <p className="max-w-2xl text-[var(--muted)]">
          {league.blurb}
        </p>
      </header>

      <div className="flex flex-wrap gap-2 border-b border-[var(--line)] pb-3">
        {(
          [
            ["live", "Live"],
            ["schedule", "Schedule"],
            ["squads", "Squads"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={`rounded-md px-4 py-2 text-sm font-semibold transition ${
              tab === id
                ? "bg-[var(--accent)] text-[var(--ink)]"
                : "text-[var(--muted)] hover:bg-white/5 hover:text-[var(--cream)]"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "live" && (
        <div className="space-y-6">
          {live.length > 0 ? (
            <section className="space-y-3">
              <h2 className="font-display text-2xl text-[var(--cream)]">
                Happening now
              </h2>
              <div className="grid gap-4 lg:grid-cols-2">
                {live.map((fixture) => (
                  <MatchCard
                    timeZone={league.timeZone}
                    key={fixture.id}
                    fixture={fixture}
                    emphasize
                    onSelectTeam={setSelectedTeam}
                  />
                ))}
              </div>
            </section>
          ) : next ? (
            <section className="space-y-3">
              <h2 className="font-display text-2xl text-[var(--cream)]">
                Up next
              </h2>
              <MatchCard
                    timeZone={league.timeZone}
                fixture={next}
                emphasize
                onSelectTeam={setSelectedTeam}
              />
              <p className="text-sm text-[var(--muted)]">
                No match is in the live window right now. This card flips to
                Live automatically when the scheduled start arrives.
              </p>
            </section>
          ) : (
            <section className="rounded-2xl border border-[var(--line)] bg-[var(--panel)] px-6 py-12 text-center">
              <p className="font-display text-3xl text-[var(--cream)]">
                Tournament wrapped
              </p>
              <p className="mt-2 text-sm text-[var(--muted)]">
                All scheduled fixtures are complete. Browse the full schedule or
                squads.
              </p>
            </section>
          )}

          {recent.length > 0 && (
            <section className="space-y-3">
              <h2 className="font-display text-2xl text-[var(--cream)]">
                Recently played
              </h2>
              <div className="grid gap-3 md:grid-cols-2">
                {recent.map((fixture) => (
                  <MatchCard
                    timeZone={league.timeZone}
                    key={fixture.id}
                    fixture={fixture}
                    onSelectTeam={setSelectedTeam}
                  />
                ))}
              </div>
            </section>
          )}
        </div>
      )}

      {tab === "schedule" && (
        <div className="space-y-8">
          {byDay.map(({ day, items }) => (
            <section key={day} className="space-y-3">
              <h2 className="font-display text-2xl text-[var(--cream)]">{day}</h2>
              <div className="grid gap-3 lg:grid-cols-2">
                {items.map((fixture) => (
                  <MatchCard
                    timeZone={league.timeZone}
                    key={fixture.id}
                    fixture={fixture}
                    onSelectTeam={setSelectedTeam}
                  />
                ))}
              </div>
            </section>
          ))}
        </div>
      )}

      {tab === "squads" && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {teams.map((team) => (
            <button
              key={team.name}
              type="button"
              onClick={() => setSelectedTeam(team.name)}
              className="rounded-2xl border border-[var(--line)] bg-[var(--panel)] px-4 py-5 text-left transition hover:border-[var(--accent)]"
            >
              <p className="font-display text-3xl text-[var(--accent)]">
                {team.abbr}
              </p>
              <p className="mt-2 text-[var(--cream)]">{team.name}</p>
              <p className="mt-1 text-sm text-[var(--muted)]">
                {squadCounts.get(team.name) ?? 0} players · view squad
              </p>
            </button>
          ))}
        </div>
      )}

      {selectedTeam && (
        <SquadDrawer
          teamName={selectedTeam}
          players={teamPlayers}
          onClose={() => setSelectedTeam(null)}
        />
      )}
    </div>
  );
}
