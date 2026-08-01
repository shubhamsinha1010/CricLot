import type { Metadata } from "next";

import { CompetitionBrowser } from "@/features/catalog";
import { listCompetitionsServer } from "@/features/catalog/server";

export const metadata: Metadata = {
  title: "Start an Auction from a League",
  description:
    "Browse curated cricket leagues and start a live auction website room — import the player pool, add teams, and go live on CricLot.",
  alternates: { canonical: "/catalog" },
};

export default async function CatalogPage() {
  let initialItems;
  try {
    initialItems = await listCompetitionsServer();
  } catch {
    initialItems = undefined;
  }

  return (
    <main className="space-y-8">
      <div>
        <p className="text-xs uppercase tracking-[0.35em] text-[var(--accent)]">
          League catalog
        </p>
        <h1 className="mt-2 font-display text-5xl text-[var(--cream)] md:text-6xl">
          Pick a tournament.
        </h1>
        <p className="mt-3 max-w-2xl text-[var(--muted)]">
          Pick a current tournament, review the auction player pool, import in one
          click, then add bidding teams and go live.
        </p>
      </div>
      <CompetitionBrowser initialItems={initialItems} />
    </main>
  );
}
