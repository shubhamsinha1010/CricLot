"use client";

import { memo, useEffect, useId, useRef, useState } from "react";

import {
  AUCTION_REACTION_EMOJIS,
  type AuctionReactionEmoji,
} from "@/lib/api/types";

type FloatingReaction = {
  id: string;
  emoji: string;
  lane: number;
};

export const LiveReactionsLayer = memo(function LiveReactionsLayer({
  reactions,
}: {
  reactions: FloatingReaction[];
}) {
  if (reactions.length === 0) return null;
  return (
    <div
      className="pointer-events-none fixed inset-0 z-40 overflow-hidden"
      aria-hidden
    >
      {reactions.map((reaction) => (
        <span
          key={reaction.id}
          className="auction-reaction"
          style={{ left: `${8 + reaction.lane * 84}%` }}
        >
          {reaction.emoji}
        </span>
      ))}
    </div>
  );
});

function SmileIcon({ className = "" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
    >
      <circle cx="12" cy="12" r="9" />
      <path d="M8.5 10.25h.01M15.5 10.25h.01" />
      <path d="M8.2 14.2c1.1 1.35 2.55 2.05 3.8 2.05s2.7-.7 3.8-2.05" />
    </svg>
  );
}

/** Gboard-style emoji trigger + popover sheet. */
export function ReactionBar({
  connected,
  onReact,
  className = "",
}: {
  connected: boolean;
  onReact: (emoji: AuctionReactionEmoji) => void;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const panelId = useId();

  useEffect(() => {
    if (!open) return;
    function onPointerDown(event: MouseEvent | TouchEvent) {
      const root = rootRef.current;
      if (!root) return;
      const target = event.target as Node | null;
      if (target && !root.contains(target)) {
        setOpen(false);
      }
    }
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("touchstart", onPointerDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("touchstart", onPointerDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div ref={rootRef} className={`relative inline-flex ${className}`}>
      <button
        type="button"
        disabled={!connected}
        className={`inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full border transition disabled:opacity-40 ${
          open
            ? "border-[var(--accent)] bg-[var(--accent)]/15 text-[var(--accent)]"
            : "border-[var(--line)] text-[var(--muted)] hover:border-[var(--accent)] hover:text-[var(--cream)]"
        }`}
        aria-label={open ? "Close emoji reactions" : "Open emoji reactions"}
        aria-expanded={open}
        aria-controls={panelId}
        title={connected ? "Emoji" : "Connect to react"}
        onClick={() => setOpen((value) => !value)}
      >
        <SmileIcon className="h-5 w-5" />
      </button>

      {open && (
        <div
          id={panelId}
          role="dialog"
          aria-label="Emoji"
          className="absolute top-full left-0 z-50 mt-2 w-[17.5rem] overflow-hidden rounded-2xl border border-black/10 bg-[#f8f9fa] text-[#202124] shadow-[0_8px_28px_rgba(0,0,0,0.28)]"
        >
          {/* Category strip — Gboard-like smile tab */}
          <div className="flex items-center gap-1 border-b border-black/8 bg-[#eef0f2] px-2 py-1.5">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-white text-[#1a73e8] shadow-sm">
              <SmileIcon className="h-4 w-4" />
            </span>
            <span className="text-xs font-medium text-[#5f6368]">Emoji</span>
          </div>

          <div className="grid grid-cols-4 gap-0.5 p-2">
            {AUCTION_REACTION_EMOJIS.map((emoji) => (
              <button
                key={emoji}
                type="button"
                disabled={!connected}
                className="flex h-12 items-center justify-center rounded-lg text-[1.65rem] leading-none transition hover:bg-black/5 active:bg-black/10 disabled:opacity-40"
                onClick={() => {
                  onReact(emoji);
                  setOpen(false);
                }}
                aria-label={`Send ${emoji}`}
              >
                {emoji}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
