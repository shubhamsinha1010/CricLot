import { CompetitionDetail } from "@/features/catalog";

export default async function CatalogCompetitionPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return (
    <main>
      <CompetitionDetail competitionId={Number(id)} />
    </main>
  );
}
