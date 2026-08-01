import type { Metadata } from "next";

import { HundredFixturesHub } from "@/features/fixtures/components/HundredFixturesHub";

export const metadata: Metadata = {
  title: "The Hundred Fixtures",
  description:
    "Browse The Hundred Men 2026 fixtures and squads, then jump into a live cricket auction room on CricLot.",
  alternates: { canonical: "/fixtures" },
};

export default function FixturesPage() {
  return (
    <main>
      <HundredFixturesHub />
    </main>
  );
}
