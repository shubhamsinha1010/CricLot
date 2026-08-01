import { AuctionBoard } from "@/features/auction";

export default async function DisplayPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return (
    <main>
      <p className="mb-4 max-w-2xl text-sm text-[var(--muted)]">
        Open this on a TV for everyone. Friends can react with emoji from the
        same link on their phones.
      </p>
      <AuctionBoard
        auctionId={Number(id)}
        accentLabel="Live display"
        chatSenderName="Spectator"
      />
    </main>
  );
}
