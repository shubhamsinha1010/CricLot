import { memo } from "react";

import { formatRole, formatUnits } from "@/shared/lib/format";
import type { AuctionState, TeamPublic } from "@/lib/api/types";

const ROLE_ORDER = ["wk", "bat", "ar", "bowl"] as const;
const ROLE_SHORT: Record<string, string> = {
  wk: "WK",
  bat: "BAT",
  ar: "AR",
  bowl: "BOWL",
};

/** Role counts so owners can see gaps (e.g. no keeper yet). */
function RoleMix({ players }: { players: TeamPublic["players"] }) {
  const counts = new Map<string, number>();
  for (const player of players) {
    const role = player.role.toLowerCase();
    counts.set(role, (counts.get(role) ?? 0) + 1);
  }
  return (
    <div className="mt-3 flex flex-wrap gap-1.5" aria-label="Squad role mix">
      {ROLE_ORDER.map((role) => {
        const count = counts.get(role) ?? 0;
        return (
          <span
            key={role}
            className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold tracking-wide ${
              count === 0
                ? "border-[var(--line)] text-[var(--muted)]/70"
                : "border-[var(--accent)]/40 text-[var(--accent)]"
            }`}
          >
            {ROLE_SHORT[role]} {count}
          </span>
        );
      })}
    </div>
  );
}

function TeamCard({
  team,
  maxSquad,
  highlight,
}: {
  team: TeamPublic;
  maxSquad: number;
  highlight?: boolean;
}) {
  const spent = team.budget_total - team.budget_remaining;
  const fill = Math.min(100, Math.round((team.squad_count / Math.max(maxSquad, 1)) * 100));

  return (
    <article
      className={`rounded-xl border px-4 py-3 ${
        highlight
          ? "border-[var(--accent)]/70 bg-[var(--panel)] shadow-[0_0_0_1px_rgba(242,201,76,0.15)]"
          : "border-[var(--line)] bg-[var(--panel-deep)]/70"
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="font-display text-xl text-[var(--cream)]">
              {team.short_code}
            </h3>
            {highlight && (
              <span className="rounded bg-[var(--accent)]/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-[var(--accent)]">
                You
              </span>
            )}
          </div>
          <p className="text-sm text-[var(--muted)]">{team.name}</p>
        </div>
        <div className="text-right text-xs text-[var(--muted)]">
          <p className="text-[var(--cream)]">
            {team.squad_count}/{maxSquad}
          </p>
          <p>{team.slots_remaining} left</p>
        </div>
      </div>

      <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-black/30">
        <div
          className="h-full rounded-full bg-[var(--accent)]"
          style={{ width: `${fill}%` }}
        />
      </div>

      <div className="mt-3 flex justify-between text-sm">
        <span className="text-[var(--accent)]">
          {formatUnits(team.budget_remaining)}
        </span>
        <span className="text-[var(--muted)]">
          spent {formatUnits(spent)} / {formatUnits(team.budget_total)}
        </span>
      </div>

      <RoleMix players={team.players} />

      {team.players.length === 0 ? (
        <p className="mt-3 text-xs text-[var(--muted)]">No buys yet</p>
      ) : (
        <ul
          className={`mt-3 space-y-1.5 overflow-auto text-sm ${
            highlight ? "max-h-52" : "max-h-36"
          }`}
        >
          {team.players.map((player) => (
            <li
              key={player.id}
              className="flex items-baseline justify-between gap-2 border-t border-[var(--line)] pt-1.5"
            >
              <span>
                <span className="text-[var(--cream)]">{player.name}</span>
                {player.id === team.captain_player_id && (
                  <span className="ml-1.5 rounded bg-[var(--accent)]/20 px-1 py-0.5 text-[10px] font-semibold text-[var(--accent)]">
                    C
                  </span>
                )}
                {player.id === team.vice_captain_player_id && (
                  <span className="ml-1.5 rounded bg-[var(--line)] px-1 py-0.5 text-[10px] font-semibold text-[var(--cream)]">
                    VC
                  </span>
                )}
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
}

export const TeamRosters = memo(function TeamRosters({
  state,
  highlightTeamId,
}: {
  state: AuctionState;
  highlightTeamId?: number;
}) {
  const ordered = [...state.teams].sort((a, b) => {
    if (a.id === highlightTeamId) return -1;
    if (b.id === highlightTeamId) return 1;
    return a.id - b.id;
  });

  return (
    <aside className="space-y-4">
      <div className="flex items-end justify-between gap-2">
        <h2 className="font-display text-2xl text-[var(--cream)]">Squads</h2>
        <p className="text-xs text-[var(--muted)]">
          {state.sold_count} sold · {state.queued_remaining} left
        </p>
      </div>

      <div className="space-y-3">
        {ordered.map((team) => (
          <TeamCard
            key={team.id}
            team={team}
            maxSquad={state.max_squad_size}
            highlight={team.id === highlightTeamId}
          />
        ))}
      </div>
    </aside>
  );
});
