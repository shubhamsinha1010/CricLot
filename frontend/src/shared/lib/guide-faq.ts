/** FAQ entries for the public how-to guide (visible copy + FAQPage schema). */
export const HOST_AUCTION_FAQS = [
  {
    question: "What is a cricket auction website?",
    answer:
      "A cricket auction website lets teams bid live on players one-by-one with a shared budget and timer — the same IPL-style flow used for friend leagues, corporates, and local tournaments. CricLot is built for that online.",
  },
  {
    question: "How do I host a live cricket auction online?",
    answer:
      "Create a room from a league catalog or upload your own player list, share the room code with friends, wait for teams to join, then start the auction as host. Players appear one at a time; the highest bid when the timer ends wins.",
  },
  {
    question: "Can friends join from different devices?",
    answer:
      "Yes. Each team opens the team console on their phone or laptop. You can also open the display board on a TV so everyone sees the current player, price, and timer together.",
  },
  {
    question: "Do I need to install an app?",
    answer:
      "No. CricLot runs in the browser. Teams only need the room code and a modern phone or computer.",
  },
  {
    question: "What happens when a player is sold or unsold?",
    answer:
      "If a team wins the bid, the player joins their squad and the purse updates. If nobody bids, the player is marked unsold. When the pool ends, the scoreboard shows standings, sold lists, and unsolds — and the host can start another unsold round if needed.",
  },
  {
    question: "Is CricLot free to use?",
    answer:
      "Yes for the MVP auction flow — create a room, invite teams, and run a full live auction without paid chat or bidding SaaS.",
  },
] as const;

export function buildFaqPageJsonLd(
  pageUrl: string,
): Record<string, unknown> {
  return {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: HOST_AUCTION_FAQS.map((item) => ({
      "@type": "Question",
      name: item.question,
      acceptedAnswer: {
        "@type": "Answer",
        text: item.answer,
      },
    })),
    url: pageUrl,
  };
}

export function buildHowToJsonLd(pageUrl: string): Record<string, unknown> {
  return {
    "@context": "https://schema.org",
    "@type": "HowTo",
    name: "How to host a cricket auction online with CricLot",
    description:
      "Step-by-step guide to running a live IPL-style player auction for friends on CricLot.",
    url: pageUrl,
    step: [
      {
        "@type": "HowToStep",
        position: 1,
        name: "Create a room",
        text: "Pick a league from the catalog or upload a custom player CSV/Excel list.",
      },
      {
        "@type": "HowToStep",
        position: 2,
        name: "Share the room code",
        text: "Send the 6-character code so friends can join and claim team names.",
      },
      {
        "@type": "HowToStep",
        position: 3,
        name: "Start the auction",
        text: "As host, start the live auction when teams are ready.",
      },
      {
        "@type": "HowToStep",
        position: 4,
        name: "Bid and fill squads",
        text: "Teams bid on each player; when the timer ends the highest bid wins and budgets update.",
      },
      {
        "@type": "HowToStep",
        position: 5,
        name: "Review the scoreboard",
        text: "After the pool, check standings, sold lists, and unsolds — optionally re-auction unsolds.",
      },
    ],
  };
}
