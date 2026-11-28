import type { Metadata } from "next";
import Link from "next/link";

import {
  buildFaqPageJsonLd,
  buildHowToJsonLd,
  HOST_AUCTION_FAQS,
} from "@/shared/lib/guide-faq";
import { getSiteUrl } from "@/shared/lib/seo";
import { JsonLd } from "@/shared/ui/JsonLd";

const TITLE = "How to Host a Cricket Auction Online";
const DESCRIPTION =
  "Step-by-step guide to hosting a live cricket auction website night with friends — create a room, share a code, bid in real time, and fill squads on CricLot.";

export const metadata: Metadata = {
  title: TITLE,
  description: DESCRIPTION,
  alternates: { canonical: "/how-to" },
  openGraph: {
    title: TITLE,
    description: DESCRIPTION,
    url: "/how-to",
  },
};

const STEPS: {
  title: string;
  body: string;
  href?: string;
  linkLabel?: string;
}[] = [
  {
    title: "Create a room",
    body: "Pick a league from the catalog, or upload your own player list with CSV/Excel.",
    href: "/catalog",
    linkLabel: "Browse leagues",
  },
  {
    title: "Share the room code",
    body: "Friends open Join, enter the code, and claim a team name with a budget.",
    href: "/join",
    linkLabel: "Join with a code",
  },
  {
    title: "Start the auction",
    body: "When everyone is in the lobby, the host starts the live auction.",
  },
  {
    title: "Bid lot by lot",
    body: "Players come up one-by-one. Teams bid while purse and squad rules allow. The timer resets on new bids.",
  },
  {
    title: "Review results",
    body: "Use the scoreboard for standings, sold lists, and unsolds. Hosts can run another unsold round if needed.",
  },
];

export default function HowToPage() {
  const pageUrl = `${getSiteUrl()}/how-to`;

  return (
    <main className="mx-auto max-w-2xl">
      <JsonLd data={buildHowToJsonLd(pageUrl)} />
      <JsonLd data={buildFaqPageJsonLd(pageUrl)} />

      <p className="text-xs uppercase tracking-[0.35em] text-[var(--accent)]">
        Guide
      </p>
      <h1 className="mt-2 font-display text-5xl tracking-wide text-[var(--cream)] md:text-6xl">
        How to host a cricket auction online
      </h1>
      <p className="mt-4 text-lg text-[var(--muted)]">
        Use CricLot as your live auction website: one room, shared timer, and
        squads that stay in sync across every phone and TV in the group.
      </p>

      <ol className="mt-12 space-y-8 border-t border-[var(--line)] pt-10">
        {STEPS.map((step, index) => (
          <li key={step.title}>
            <p className="text-xs uppercase tracking-[0.25em] text-[var(--accent)]">
              Step {index + 1}
            </p>
            <h2 className="mt-1 font-display text-2xl text-[var(--cream)]">
              {step.title}
            </h2>
            <p className="mt-2 text-[var(--muted)]">{step.body}</p>
            {step.href && step.linkLabel ? (
              <p className="mt-3">
                <Link
                  href={step.href}
                  className="text-sm font-semibold text-[var(--accent)] underline-offset-2 hover:underline"
                >
                  {step.linkLabel} →
                </Link>
              </p>
            ) : null}
          </li>
        ))}
      </ol>

      <section
        id="points"
        className="mt-16 scroll-mt-24 border-t border-[var(--line)] pt-10"
      >
        <h2 className="font-display text-3xl text-[var(--cream)]">
          Match points (after the auction)
        </h2>
        <p className="mt-3 text-[var(--muted)]">
          Once squads are filled, each team can pick a captain and vice-captain
          from their bought players. If they skip it, we default to their two
          highest buys. The host then uploads finished-match JSON from
          Cricsheet. Points follow a CricBattle-style sheet.
        </p>
        <ul className="mt-4 list-disc space-y-2 pl-5 text-[var(--muted)]">
          <li>
            <strong className="text-[var(--cream)]">Captain ×3</strong>,{" "}
            <strong className="text-[var(--cream)]">vice-captain ×2</strong>{" "}
            (same multipliers CricBattle publishes). Skip the pick and we
            default to your two highest buys.
          </li>
          <li>
            <strong className="text-[var(--cream)]">Man of the match +40</strong>{" "}
            (from the Cricsheet match file).
          </li>
          <li>
            Playing XI +2. Batting: 1 per run, +1 four, +2 six, milestones at
            30/50/100, duck −2.
          </li>
          <li>
            Strike rate (min 10 balls): &gt;170 +6, 150–170 +4, 130–150 +2;
            60–70 −2, 50–60 −4, under 50 −6.
          </li>
          <li>
            Bowling: 25 per wicket, +8 bowled/LBW, 3/4/5-wicket hauls, maiden
            +12.
          </li>
          <li>
            Economy (min 2 overs): under 5 +6, 5–6 +4, 6–7 +2; 10–11 −2, 11–12
            −4, over 12 −6.
          </li>
          <li>
            Fielding: catch 8, stumping 12, run-out 12 (direct) / 6 (assist), 3
            catches +4.
          </li>
          <li>
            Set C/VC on your team console; view totals on Scoreboard → Match
            points.
          </li>
        </ul>
      </section>

      <section className="mt-16 border-t border-[var(--line)] pt-10">
        <h2 className="font-display text-3xl text-[var(--cream)]">
          Frequently asked questions
        </h2>
        <div className="mt-8 space-y-8">
          {HOST_AUCTION_FAQS.map((item) => (
            <div key={item.question}>
              <h3 className="font-display text-xl text-[var(--cream)]">
                {item.question}
              </h3>
              <p className="mt-2 text-[var(--muted)]">{item.answer}</p>
            </div>
          ))}
        </div>
      </section>

      <p className="mt-14 text-sm text-[var(--muted)]">
        Ready to run yours?{" "}
        <Link
          href="/catalog"
          className="font-semibold text-[var(--accent)] underline-offset-2 hover:underline"
        >
          Start from a league
        </Link>{" "}
        or{" "}
        <Link
          href="/"
          className="font-semibold text-[var(--accent)] underline-offset-2 hover:underline"
        >
          go home
        </Link>
        .
      </p>
    </main>
  );
}
