"use client";

import { useEffect, useRef } from "react";

import { VoiceChatDockLazy as VoiceChatDock } from "@/features/auction/components/VoiceChatDockLazy";
import { useAuctionRoom } from "@/features/auction/hooks/useAuctionRoom";

/**
 * While the auction is pending, subscribe to the auction WS and refresh the
 * lobby whenever teams/status change (joins, kicks, start).
 */
export function LobbyLiveSync({
  auctionId,
  onChange,
  displayName,
}: {
  auctionId: number;
  onChange: () => void;
  displayName?: string;
}) {
  const { state, sendVoice, attachVoiceHandler } = useAuctionRoom(auctionId);
  const onChangeRef = useRef(onChange);
  onChangeRef.current = onChange;

  const teamSig = state?.teams.map((t) => t.id).join(",") ?? "";
  const status = state?.status ?? "";

  useEffect(() => {
    if (!status) return;
    onChangeRef.current();
  }, [teamSig, status]);

  return (
    <VoiceChatDock
      sendVoice={sendVoice}
      attachVoiceHandler={attachVoiceHandler}
      displayName={displayName}
    />
  );
}
