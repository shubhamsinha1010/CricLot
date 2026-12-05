import type { CatalogFixture } from "@/features/catalog/types";

/** Typical Hundred men's match window for "live" without a live feed. */
const LIVE_WINDOW_MS = 3 * 60 * 60 * 1000;

export type MatchPhase = "upcoming" | "live" | "completed";

export function fixturePhase(
  fixture: CatalogFixture,
  now: Date = new Date(),
): MatchPhase {
  const start = new Date(fixture.starts_at).getTime();
  const t = now.getTime();
  if (Number.isNaN(start)) return "upcoming";
  if (t < start) return "upcoming";
  if (t <= start + LIVE_WINDOW_MS) return "live";
  return "completed";
}

export function formatFixtureWhen(iso: string, timeZone: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat("en-GB", {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
    timeZone,
  }).format(d);
}

export function formatFixtureDay(iso: string, timeZone: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat("en-GB", {
    weekday: "long",
    day: "numeric",
    month: "long",
    timeZone,
  }).format(d);
}

export function groupFixturesByDay(
  fixtures: CatalogFixture[],
  timeZone: string,
): { day: string; items: CatalogFixture[] }[] {
  const map = new Map<string, CatalogFixture[]>();
  for (const fixture of fixtures) {
    const key = formatFixtureDay(fixture.starts_at, timeZone);
    const list = map.get(key) ?? [];
    list.push(fixture);
    map.set(key, list);
  }
  return [...map.entries()].map(([day, items]) => ({ day, items }));
}

export function pickLiveAndNext(
  fixtures: CatalogFixture[],
  now: Date = new Date(),
): { live: CatalogFixture[]; next: CatalogFixture | null; recent: CatalogFixture[] } {
  const live = fixtures.filter((f) => fixturePhase(f, now) === "live");
  const upcoming = fixtures
    .filter((f) => fixturePhase(f, now) === "upcoming")
    .sort(
      (a, b) =>
        new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime(),
    );
  const recent = fixtures
    .filter((f) => fixturePhase(f, now) === "completed" && f.stage === "league")
    .sort(
      (a, b) =>
        new Date(b.starts_at).getTime() - new Date(a.starts_at).getTime(),
    )
    .slice(0, 4);
  return { live, next: upcoming[0] ?? null, recent };
}
