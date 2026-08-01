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
        <p className="text-xs uppercase tracking-[0.35em] text-[var(--accent)]">
          How it works
        </p>
        <h2 className="mt-3 font-display text-3xl tracking-wide text-[var(--cream)] md:text-4xl">
          Online auction website for cricket nights
        </h2>
        <p className="mt-4 text-base leading-relaxed text-[var(--muted)]">
          Host a live player auction in minutes — import a league pool or your
          own list, invite teams with a room code, and bid IPL-style with a
          shared timer, purses, and squads.
        </p>

        <ol className="mt-8 space-y-5">
          <li className="flex gap-4">
            <span
              className="mt-0.5 font-display text-xl text-[var(--accent)]"
              aria-hidden
            >
              01
            </span>
            <div>
              <p className="font-semibold text-[var(--cream)]">
                Bid live on every screen
              </p>
              <p className="mt-1 text-sm leading-relaxed text-[var(--muted)]">
                Host, team, and display boards stay in sync while players come
                up one by one.
              </p>
            </div>
          </li>
          <li className="flex gap-4">
            <span
              className="mt-0.5 font-display text-xl text-[var(--accent)]"
              aria-hidden
            >
              02
            </span>
            <div>
              <p className="font-semibold text-[var(--cream)]">
                Server-kept timer and budgets
              </p>
              <p className="mt-1 text-sm leading-relaxed text-[var(--muted)]">
                The hold clock and purses live on the server, so every client
                sees the same auction state.
              </p>
            </div>
          </li>
          <li className="flex gap-4">
            <span
              className="mt-0.5 font-display text-xl text-[var(--accent)]"
              aria-hidden
            >
              03
            </span>
            <div>
              <p className="font-semibold text-[var(--cream)]">
                Finish with a clear scoreboard
              </p>
              <p className="mt-1 text-sm leading-relaxed text-[var(--muted)]">
                Review sold and unsold lists when the pool ends — ready for
                friends, corporates, or local tournaments.
              </p>
            </div>
          </li>
        </ol>

        <div className="mt-10 flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center">
          <Link
            href="/how-to"
            className="inline-flex rounded-md bg-[var(--accent)] px-5 py-3 text-sm font-semibold text-[var(--ink)] transition hover:brightness-110"
          >
            How to host an auction
          </Link>
          <Link
            href="/catalog"
            className="inline-flex rounded-md border border-[var(--line)] px-5 py-3 text-sm font-semibold text-[var(--cream)] transition hover:border-[var(--accent)]"
          >
            Pick a league
          </Link>
          <Link
            href="/join"
            className="inline-flex rounded-md border border-[var(--line)] px-5 py-3 text-sm font-semibold text-[var(--cream)] transition hover:border-[var(--accent)]"
          >
            Join with a code
          </Link>
        </div>
      </section>
    </main>
  );
}
