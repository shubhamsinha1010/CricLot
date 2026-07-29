import { HostConsoleGate } from "@/features/auction/components/HostConsoleGate";

export default async function HostPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ hostKey?: string }>;
}) {
  const { id } = await params;
  const { hostKey } = await searchParams;

  return (
    <main>
      <HostConsoleGate auctionId={Number(id)} hostKey={hostKey} />
    </main>
  );
}
