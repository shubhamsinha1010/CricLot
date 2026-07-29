import { TeamConsoleGate } from "@/features/auction/components/TeamConsoleGate";

export default async function TeamPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ teamKey?: string; teamId?: string }>;
}) {
  const { id } = await params;
  const { teamKey, teamId } = await searchParams;

  return (
    <main>
      <TeamConsoleGate
        auctionId={Number(id)}
        teamKey={teamKey}
        teamId={teamId ? Number(teamId) : undefined}
      />
    </main>
  );
}
