import { RoomLobby } from "@/features/rooms/components/RoomLobby";

export default async function RoomPage({
  params,
}: {
  params: Promise<{ code: string }>;
}) {
  const { code } = await params;
  return (
    <main>
      <RoomLobby roomCode={code.toUpperCase()} />
    </main>
  );
}
