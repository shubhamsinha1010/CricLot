import type { Metadata } from "next";
import Link from "next/link";

import { SECTIONS, type PointsRow } from "@/features/points/scoringTables";

const TITLE = "Fantasy Points System";
const DESCRIPTION =
  "CricLot match fantasy points: batting, bowling, fielding, strike rate, economy, man of the match, and captain multipliers.";

export const metadata: Metadata = {
  title: TITLE,
  description: DESCRIPTION,
  alternates: { canonical: "/points" },
  openGraph: {
    title: TITLE,
    description: DESCRIPTION,
    url: "/points",
  },
};

function PointsTable({ rows }: { rows: PointsRow[] }) {
  const showNote = rows.some((row) => row.note);
  return (
    <div className="overflow-x-auto border-t border-[var(--line)]">
      <table className="w-full min-w-[20rem] border-collapse text-left text-sm">
        <thead>
          <tr className="text-[10px] uppercase tracking-[0.18em] text-[var(--muted)]">
            <th className="py-3 pr-4 font-medium">Action</th>
            <th className="py-3 pr-4 font-medium tabular-nums">Points</th>
            {showNote && <th className="py-3 font-medium">Note</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={row.action}
              className="border-t border-[var(--line)] text-[var(--cream)]"
            >
              <td className="py-3 pr-4 align-top">{row.action}</td>
              <td className="py-3 pr-4 align-top font-semibold tabular-nums text-[var(--accent)]">
                {row.points}
              </td>
              {showNote && (
                <td className="py-3 align-top text-[var(--muted)]">
                  {row.note ?? ""}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function PointsSystemPage() {
  return (
    <main className="mx-auto max-w-3xl">
      <p className="text-xs uppercase tracking-[0.35em] text-[var(--accent)]">
        Scoring
      </p>
      <h1 className="mt-2 font-display text-5xl tracking-wide text-[var(--cream)] md:text-6xl">
        Points system
      </h1>
      <p className="mt-4 max-w-2xl text-lg text-[var(--muted)]">
        After the auction, real match performances earn fantasy points for the
        team that bought each player. Numbers below are the live CricLot sheet
        (CricBattle-style T20).
      </p>

      <nav
        aria-label="Jump to section"
        className="mt-8 flex flex-wrap gap-x-4 gap-y-2 border-t border-[var(--line)] pt-6 text-sm"
      >
        {SECTIONS.map((section) => (
          <a
            key={section.id}
            href={`#${section.id}`}
            className="text-[var(--muted)] underline-offset-2 hover:text-[var(--cream)] hover:underline"
          >
            {section.title}
          </a>
        ))}
      </nav>

      <div className="mt-4 space-y-14">
        {SECTIONS.map((section) => (
          <section
            key={section.id}
            id={section.id}
            className="scroll-mt-24 border-t border-[var(--line)] pt-8"
          >
            <h2 className="font-display text-3xl text-[var(--cream)]">
              {section.title}
            </h2>
            {section.intro ? (
              <p className="mt-2 text-sm text-[var(--muted)]">{section.intro}</p>
            ) : null}
            <div className="mt-4">
              <PointsTable rows={section.rows} />
            </div>
          </section>
        ))}
      </div>

      <p className="mt-16 border-t border-[var(--line)] pt-8 text-sm text-[var(--muted)]">
        Hosts import finished matches from Cricsheet on{" "}
        <span className="text-[var(--cream)]">Scoreboard → Match points</span>.
        See also{" "}
        <Link
          href="/how-to"
          className="font-semibold text-[var(--accent)] underline-offset-2 hover:underline"
        >
          how to host
        </Link>
        .
      </p>
    </main>
  );
}
