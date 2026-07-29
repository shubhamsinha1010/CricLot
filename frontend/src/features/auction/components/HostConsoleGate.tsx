"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { HostConsole } from "@/features/auction/components/HostConsole";
import { useAuthUser } from "@/features/auth/components/AuthPanel";
import { getAuctionSeat } from "@/features/tournament/api";
import { ApiError } from "@/lib/api/client";

export function HostConsoleGate({
  auctionId,
  hostKey,
}: {
  auctionId: number;
  hostKey?: string;
}) {
  const router = useRouter();
  const { user, ready } = useAuthUser();
  const [allowed, setAllowed] = useState(Boolean(hostKey));
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(!hostKey);

  useEffect(() => {
    if (hostKey) {
      setAllowed(true);
      setLoading(false);
      return;
    }
    if (!ready) return;
    if (!user) {
      router.replace(`/login?next=/auctions/${auctionId}/host`);
      return;
    }
    let cancelled = false;
    setLoading(true);
    getAuctionSeat(auctionId)
      .then((seat) => {
        if (cancelled) return;
        if (!seat.is_host) {
          setError("Only the room host can open host controls.");
          setAllowed(false);
          return;
        }
        setAllowed(true);
        setError(null);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof ApiError ? err.message : "Could not verify host seat",
          );
          setAllowed(false);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [auctionId, hostKey, ready, user, router]);

  if (!ready || loading) {
    return <p className="text-[var(--muted)]">Checking host access…</p>;
  }
  if (error) {
    return (
      <div className="space-y-3">
        <p className="text-[var(--danger)]">{error}</p>
        <Link href="/" className="text-sm text-[var(--accent)] underline">
          Back home
        </Link>
      </div>
    );
  }
  if (!allowed) {
    return <p className="text-[var(--muted)]">Redirecting…</p>;
  }

  return <HostConsole auctionId={auctionId} hostKey={hostKey} />;
}
