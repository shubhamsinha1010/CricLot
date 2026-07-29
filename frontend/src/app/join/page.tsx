import { JoinRoomForm } from "@/features/rooms/components/JoinRoomForm";

export default function JoinPage() {
  return (
    <main className="mx-auto max-w-md">
      <p className="text-xs uppercase tracking-[0.35em] text-[var(--accent)]">
        Join room
      </p>
      <h1 className="mt-2 font-display text-5xl text-[var(--cream)]">
        Enter code
      </h1>
      <p className="mt-2 mb-6 text-[var(--muted)]">
        Ask the host for the 6-character room code, then set your team name.
      </p>
      <JoinRoomForm />
    </main>
  );
}
