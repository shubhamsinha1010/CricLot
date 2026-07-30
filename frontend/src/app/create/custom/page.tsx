import { CustomPlayerImportForm } from "@/features/rooms/components/CustomPlayerImportForm";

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
