"use client";

import { useLotCountdown } from "@/features/auction/hooks/useAuctionRoom";
import { secondsLabel } from "@/shared/lib/format";

/**
 * Owns the countdown ticker so parent auction boards don't re-render every 200ms.
 */
export function LotCountdownDisplay({
  endsAt,
  serverTime,
  fallback = "—",
  urgentWhenLive = false,
  className = "",
}: {
  endsAt: string | null | undefined;
  serverTime: string | undefined;
  fallback?: string;
  /** Apply urgent pulse when ≤5s remain (lot timer only). */
  urgentWhenLive?: boolean;
  className?: string;
}) {
  const remainingMs = useLotCountdown(endsAt, serverTime);
  const urgent =
    urgentWhenLive && remainingMs > 0 && remainingMs <= 5000;

  return (
    <p
      className={`${className} ${
        urgent ? "timer-urgent" : "text-[var(--accent)]"
      }`}
    >
      {endsAt ? secondsLabel(remainingMs) : fallback}
    </p>
  );
}
