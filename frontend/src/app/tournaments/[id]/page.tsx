import { TournamentSetup } from "@/features/tournament";

export default async function TournamentPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return (
    <main>
      <TournamentSetup tournamentId={Number(id)} />
    </main>
  );
}
