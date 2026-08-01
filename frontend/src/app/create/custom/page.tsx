import type { Metadata } from "next";

import { CustomPlayerImportForm } from "@/features/rooms/components/CustomPlayerImportForm";

export const metadata: Metadata = {
  title: "Custom Player Auction Room",
  description:
    "Upload your own player list and host a live cricket auction online — CSV or Excel import, then share a room code on CricLot.",
  alternates: { canonical: "/create/custom" },
};

export default function CreateCustomRoomPage() {
  return (
    <main>
      <p className="text-xs uppercase tracking-[0.35em] text-[var(--accent)]">
        Custom list
      </p>
      <h1 className="mt-2 font-display text-5xl text-[var(--cream)]">
        Import players
      </h1>
      <p className="mt-2 max-w-xl text-[var(--muted)]">
        Upload a CSV or Excel sheet of your own auction pool, then share the
        room code like any other CricLot room.
      </p>
      <CustomPlayerImportForm />
    </main>
  );
}
