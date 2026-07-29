import { AuctionBoard } from "@/features/auction";

export default async function DisplayPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return (
    <main>
      <AuctionBoard auctionId={Number(id)} accentLabel="Live display" />
    </main>
  );
}
