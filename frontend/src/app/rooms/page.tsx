import { MyRoomsList } from "@/features/rooms/components/MyRoomsList";

export default function MyRoomsPage() {
  return (
    <main className="space-y-8">
      <div className="space-y-2">
        <p className="text-xs uppercase tracking-[0.35em] text-[var(--accent)]">
          Your auctions
        </p>
        <h1 className="font-display text-5xl text-[var(--cream)]">My rooms</h1>
        <p className="text-[var(--muted)]">
          Rooms you created or joined — open one to return to the lobby.
        </p>
      </div>
      <MyRoomsList />
    </main>
  );
}
