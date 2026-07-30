"use client";

import { useEffect, useState } from "react";

import {
  isAuctionSfxMuted,
  setAuctionSfxMuted,
  subscribeAuctionSfxMute,
  unlockAuctionAudio,
} from "@/features/auction/lib/auctionSfx";

export function AuctionSoundToggle({ className = "" }: { className?: string }) {
  const [muted, setMuted] = useState(false);

  useEffect(() => {
    setMuted(isAuctionSfxMuted());
    return subscribeAuctionSfxMute(setMuted);
  }, []);

  return (
    <button
      type="button"
      className={`rounded-full border border-[var(--line)] px-2.5 py-1 text-[var(--muted)] transition hover:border-[var(--accent)] hover:text-[var(--cream)] ${className}`}
      aria-pressed={!muted}
      aria-label={muted ? "Unmute sold sound" : "Mute sold sound"}
      title={
        muted
          ? "Sound off — tap to unmute sold cues"
          : "Sound on — tap to mute sold cues"
      }
      onClick={() => {
        const next = !muted;
        setAuctionSfxMuted(next);
        setMuted(next);
        if (!next) void unlockAuctionAudio();
      }}
    >
      {muted ? "Sound off" : "Sound on"}
    </button>
  );
}

/** Unlock Web Audio after the first pointer/keydown in an auction room. */
export function useUnlockAuctionAudio(): void {
  useEffect(() => {
    const unlock = () => {
      void unlockAuctionAudio();
    };
    window.addEventListener("pointerdown", unlock, { once: true });
    window.addEventListener("keydown", unlock, { once: true });
    return () => {
      window.removeEventListener("pointerdown", unlock);
      window.removeEventListener("keydown", unlock);
    };
  }, []);
}
