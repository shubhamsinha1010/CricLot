"use client";

import { useEffect, useState } from "react";

import type { AuctionConnection } from "@/features/auction/hooks/useAuctionRoom";
import { Button } from "@/shared/ui/Button";

const RECONNECTED_FLASH_MS = 2800;
/** Avoid a flash of “connecting” on fast first connect. */
const CONNECTING_BANNER_DELAY_MS = 700;

export function ConnectionBanner({
  connection,
  reconnectedAt,
  onRetry,
  className = "",
}: {
  connection: AuctionConnection;
  reconnectedAt?: number | null;
  onRetry?: () => void;
  className?: string;
}) {
  const [showConnecting, setShowConnecting] = useState(false);
  const [showReconnected, setShowReconnected] = useState(false);

  useEffect(() => {
    if (connection !== "connecting") {
      setShowConnecting(false);
      return;
    }
    const timer = window.setTimeout(
      () => setShowConnecting(true),
      CONNECTING_BANNER_DELAY_MS,
    );
    return () => window.clearTimeout(timer);
  }, [connection]);

  useEffect(() => {
    if (!reconnectedAt) return;
    setShowReconnected(true);
    const timer = window.setTimeout(
      () => setShowReconnected(false),
      RECONNECTED_FLASH_MS,
    );
    return () => window.clearTimeout(timer);
  }, [reconnectedAt]);

  if (connection === "connected") {
    if (!showReconnected) return null;
    return (
      <div
        className={`rounded-2xl border border-[var(--success)]/40 bg-[var(--success)]/10 px-4 py-3 ${className}`}
        role="status"
      >
        <p className="font-semibold text-[var(--success)]">Back online</p>
        <p className="mt-0.5 text-sm text-[var(--cream)]">
          Live feed restored — timer and bids are in sync again.
        </p>
      </div>
    );
  }

  if (connection === "connecting" && !showConnecting) {
    return null;
  }

  const reconnecting = connection === "reconnecting";

  return (
    <div
      className={`rounded-2xl border px-4 py-3.5 ${
        reconnecting
          ? "border-[var(--danger)]/50 bg-[var(--danger)]/12"
          : "border-[var(--accent)]/40 bg-[var(--accent)]/10"
      } ${className}`}
      role="alert"
      aria-live="assertive"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <p
            className={`flex items-center gap-2 font-display text-lg tracking-wide ${
              reconnecting ? "text-[var(--danger)]" : "text-[var(--accent)]"
            }`}
          >
            <span
              className={`h-2.5 w-2.5 shrink-0 rounded-full ${
                reconnecting
                  ? "bg-[var(--danger)] connection-pulse"
                  : "bg-[var(--accent)] connection-pulse"
              }`}
              aria-hidden
            />
            {reconnecting ? "You’re disconnected" : "Connecting to live feed"}
          </p>
          <p className="mt-1 text-sm text-[var(--cream)]">
            {reconnecting
              ? "Trying to reconnect automatically. Prices, timer, and bids may be out of date until you’re back."
              : "Hang on — opening the realtime auction channel."}
          </p>
        </div>
        {onRetry && (
          <Button
            type="button"
            variant="secondary"
            className="!px-3 !py-2 text-xs"
            onClick={onRetry}
          >
            Retry now
          </Button>
        )}
      </div>
    </div>
  );
}
