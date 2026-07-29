"use client";

import { useEffect, useRef } from "react";

import { useAuctionRoom } from "@/features/auction/hooks/useAuctionRoom";

/**
 * While the auction is pending, subscribe to the auction WS and refresh the
 * lobby whenever teams/status change (joins, kicks, start).
 */
export function LobbyLiveSync({
  auctionId,
  onChange,
}: {
  auctionId: number;
  onChange: () => void;
}) {
  const { state } = useAuctionRoom(auctionId);
  const onChangeRef = useRef(onChange);
  onChangeRef.current = onChange;

  const teamSig = state?.teams.map((t) => t.id).join(",") ?? "";
  const status = state?.status ?? "";

  useEffect(() => {
    if (!status) return;
    onChangeRef.current();
  }, [teamSig, status]);

  return null;
}
