import type { Metadata } from "next";
import Link from "next/link";

import { loadFixturesBundle } from "@/features/catalog/server";
import { FixturesHub } from "@/features/fixtures/components/HundredFixturesHub";
import { FIXTURE_LEAGUES } from "@/features/fixtures/lib/leagues";

export const metadata: Metadata = {
  title: "Cricket Fixtures",
  description:
    "Browse Big Bash League and The Hundred fixtures and squads, then jump into a live cricket auction room on CricLot.",
  alternates: { canonical: "/fixtures" },
};

export default async function FixturesPage({
  searchParams,
}: {
  searchParams: Promise<{ league?: string }>;
}) {
  const { league: key } = await searchParams;
  const league =
    FIXTURE_LEAGUES.find((item) => item.key === key) ?? FIXTURE_LEAGUES[0];
  const bundle = await loadFixturesBundle(league.competitionId).catch(
    () => undefined,
  );

  return (
    <main>
      <nav aria-label="League" className="mb-6 flex flex-wrap gap-2">
        {FIXTURE_LEAGUES.map((item) => (
          <Link
            key={item.key}
            href={`/fixtures?league=${item.key}`}
            aria-current={item.key === league.key ? "page" : undefined}
            className={`rounded-full border px-4 py-2.5 text-sm font-semibold ${
              item.key === league.key
                ? "border-[var(--accent)] text-[var(--accent)]"
                : "border-[var(--line)] text-[var(--muted)]"
            }`}
          >
            {item.name}
          </Link>
        ))}
      </nav>
      <FixturesHub
        key={league.key}
        league={league}
        initialFixtures={bundle?.fixtures}
        initialDetail={bundle?.detail}
      />
    </main>
  );
}
