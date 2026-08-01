"use client";

import Link from "next/link";

import { useAuthUser } from "@/features/auth/components/AuthPanel";
import { CreateTournamentForm } from "@/features/tournament";
import { JoinRoomForm } from "@/features/rooms/components/JoinRoomForm";

export function HomeInteractive() {
  const { user } = useAuthUser();

  return (
    <>
      <div className="mt-8 flex flex-wrap gap-3">
        <Link
          href="/catalog"
          className="inline-flex rounded-md bg-[var(--accent)] px-5 py-3 text-sm font-semibold text-[var(--ink)] transition hover:brightness-110"
        >
          Create room from a league
        </Link>
        <Link
          href="/create/custom"
          className="inline-flex rounded-md border border-[var(--line)] px-5 py-3 text-sm font-semibold text-[var(--cream)] transition hover:border-[var(--accent)]"
        >
          Upload your own players
        </Link>
        <Link
          href="/join"
          className="inline-flex rounded-md border border-[var(--line)] px-5 py-3 text-sm font-semibold text-[var(--cream)] transition hover:border-[var(--accent)]"
        >
          Join with a code
        </Link>
        {user && (
          <Link
            href="/rooms"
            className="inline-flex rounded-md border border-[var(--line)] px-5 py-3 text-sm font-semibold text-[var(--cream)] transition hover:border-[var(--accent)]"
          >
            My rooms
          </Link>
        )}
      </div>

      <div className="mt-14 grid gap-8 border-t border-[var(--line)] pt-10 lg:grid-cols-2">
        <div className="rounded-2xl border border-[var(--line)] bg-[var(--panel)] p-6">
          <h2 className="font-display text-2xl text-[var(--cream)]">
            Join with a code
          </h2>
          <p className="mt-2 mb-5 text-sm text-[var(--muted)]">
            Got a code from a friend? Join here.
          </p>
          <JoinRoomForm />
        </div>
        <div className="rounded-2xl border border-[var(--line)] bg-[var(--panel)] p-6">
          <h2 className="font-display text-2xl text-[var(--cream)]">
            Or start from scratch
          </h2>
          <p className="mt-2 mb-5 text-sm text-[var(--muted)]">
            Blank room — add teams and players yourself.
          </p>
          <CreateTournamentForm />
        </div>
      </div>
    </>
  );
}
