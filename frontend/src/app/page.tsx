import type { Metadata } from "next";
import Link from "next/link";

import { HomeCtas, HomeForms } from "@/features/home";
import { BRAND_NAME, BRAND_TAGLINE } from "@/shared/lib/brand";
import {
  DEFAULT_DESCRIPTION,
  DEFAULT_TITLE,
} from "@/shared/lib/seo";
import { buildSiteJsonLd } from "@/shared/lib/site-json-ld";
import { JsonLd } from "@/shared/ui/JsonLd";

export const metadata: Metadata = {
  title: { absolute: DEFAULT_TITLE },
  description: DEFAULT_DESCRIPTION,
  alternates: { canonical: "/" },
};

export default function HomePage() {
  return (
    <main>
      <JsonLd data={buildSiteJsonLd()} />

      <h1 className="font-display text-6xl leading-none tracking-wide text-[var(--cream)] md:text-8xl">
        {BRAND_NAME}
      </h1>
      <p className="mt-5 max-w-xl text-lg text-[var(--muted)]">
        {BRAND_TAGLINE}
      </p>

      <HomeCtas />
      <HomeForms />

      <section className="mt-16 max-w-2xl border-t border-[var(--line)] pt-10">
        <h2 className="font-display text-3xl tracking-wide text-[var(--cream)] md:text-4xl">
          Online auction website for cricket nights
        </h2>
        <p className="mt-4 text-[var(--muted)]">
          Host a live player auction online in minutes. Import a league pool or
          your own list, invite teams with a room code, and run IPL-style
          bidding with a shared timer, purses, and squads — built for friends,
          corporates, and local tournaments.
        </p>
        <ul className="mt-5 space-y-2 text-sm text-[var(--muted)]">
          <li>Real-time bidding across host, team, and display screens</li>
          <li>Server-kept timer and budgets so every client stays in sync</li>
          <li>Scoreboard with sold and unsold lists when the auction ends</li>
        </ul>
        <p className="mt-6 text-sm text-[var(--muted)]">
          New to hosting?{" "}
          <Link
            href="/how-to"
            className="font-semibold text-[var(--accent)] underline-offset-2 hover:underline"
          >
            How to host a cricket auction online
          </Link>
          . Or{" "}
          <Link
            href="/catalog"
            className="font-semibold text-[var(--accent)] underline-offset-2 hover:underline"
          >
            pick a league
          </Link>{" "}
          /{" "}
          <Link
            href="/join"
            className="font-semibold text-[var(--accent)] underline-offset-2 hover:underline"
          >
            join with a code
          </Link>
          .
        </p>
      </section>
    </main>
  );
}
