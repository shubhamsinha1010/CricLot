import type { Metadata } from "next";

import { loadHundredFixturesBundle } from "@/features/catalog/server";
import { HundredFixturesHub } from "@/features/fixtures/components/HundredFixturesHub";

export const metadata: Metadata = {
  title: "The Hundred Fixtures",
  description:
    "Browse The Hundred Men 2026 fixtures and squads, then jump into a live cricket auction room on CricLot.",
  alternates: { canonical: "/fixtures" },
};

export default async function FixturesPage() {
  let initialFixtures;
  let initialDetail;
  try {
    const bundle = await loadHundredFixturesBundle();
    initialFixtures = bundle.fixtures;
    initialDetail = bundle.detail;
  } catch {
    initialFixtures = undefined;
    initialDetail = undefined;
  }

  return (
    <main>
      <HundredFixturesHub
        initialFixtures={initialFixtures}
        initialDetail={initialDetail}
      />
    </main>
  );
}
