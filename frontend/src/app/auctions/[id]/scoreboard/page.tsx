import { AuctionScoreboard } from "@/features/auction";

export default async function ScoreboardPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ teamId?: string; room?: string }>;
}) {
  const { id } = await params;
  const { teamId, room } = await searchParams;
  return (
    <main>
      <AuctionScoreboard
        auctionId={Number(id)}
        highlightTeamId={teamId ? Number(teamId) : undefined}
        roomCode={room}
      />
    </main>
  );
}
