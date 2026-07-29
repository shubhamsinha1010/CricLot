"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { TeamConsole } from "@/features/auction/components/TeamConsole";
import { useAuthUser } from "@/features/auth/components/AuthPanel";
import { getAuctionSeat } from "@/features/tournament/api";
import { ApiError } from "@/lib/api/client";

export function TeamConsoleGate({
  auctionId,
  teamId: teamIdParam,
  teamKey,
}: {
  auctionId: number;
  teamId?: number;
  teamKey?: string;
}) {
  const router = useRouter();
  const { user, ready } = useAuthUser();
  const [teamId, setTeamId] = useState<number | null>(teamIdParam ?? null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(!(teamKey && teamIdParam));

  useEffect(() => {
    if (teamKey && teamIdParam) {
      setTeamId(teamIdParam);
      setLoading(false);
      return;
    }
    if (!ready) return;
    if (!user) {
      router.replace(`/login?next=/auctions/${auctionId}/team`);
      return;
    }
    let cancelled = false;
    setLoading(true);
    getAuctionSeat(auctionId)
      .then((seat) => {
        if (cancelled) return;
        if (!seat.team) {
          setError(
            "You don’t have a team in this auction. Join from the room lobby first.",
          );
          setTeamId(null);
          return;
        }
        setTeamId(seat.team.id);
        setError(null);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof ApiError ? err.message : "Could not verify team seat",
          );
          setTeamId(null);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [auctionId, teamKey, teamIdParam, ready, user, router]);

  if (!ready || loading) {
    return <p className="text-[var(--muted)]">Checking your team seat…</p>;
  }
  if (error || teamId == null) {
    return (
      <div className="space-y-3">
        <p className="text-[var(--danger)]">
          {error ?? "Team seat not found."}
        </p>
        <Link href="/rooms" className="text-sm text-[var(--accent)] underline">
          My rooms
        </Link>
      </div>
    );
  }

  return (
    <TeamConsole auctionId={auctionId} teamId={teamId} teamKey={teamKey} />
  );
}
