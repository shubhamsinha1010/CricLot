/** Leagues shown on /fixtures; the first one is the default. */
export const FIXTURE_LEAGUES = [
  {
    key: "bbl",
    competitionId: 2026004,
    name: "Big Bash League",
    timeZone: "Australia/Sydney",
    blurb:
      "BBL|16 schedule in Sydney time. Squads are the 2025-26 lists from the auction pool. Tap any team to open them.",
  },
  {
    key: "hundred",
    competitionId: 2026002,
    name: "The Hundred",
    timeZone: "Europe/London",
    blurb:
      "Full men's schedule in UK time, with franchise squads from the auction pool. Tap any team to open them.",
  },
] as const;

export type FixtureLeague = (typeof FIXTURE_LEAGUES)[number];
