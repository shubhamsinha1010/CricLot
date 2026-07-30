"use client";

import {
  AUCTION_REACTION_EMOJIS,
  type AuctionReactionEmoji,
} from "@/lib/api/types";

type FloatingReaction = {
  id: string;
  emoji: string;
  lane: number;
};

export function LiveReactionsLayer({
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
}

export function ReactionBar({
  connected,
  onReact,
  className = "",
}: {
  connected: boolean;
  onReact: (emoji: AuctionReactionEmoji) => void;
  className?: string;
}) {
  return (
    <div
      className={`flex flex-wrap items-center gap-1.5 ${className}`}
      role="group"
      aria-label="Live reactions"
    >
      <span className="mr-1 text-[10px] uppercase tracking-[0.2em] text-[var(--muted)]">
        React
      </span>
      {AUCTION_REACTION_EMOJIS.map((emoji) => (
        <button
          key={emoji}
          type="button"
          disabled={!connected}
          className="rounded-md border border-[var(--line)] bg-[var(--panel)] px-2 py-1.5 text-lg leading-none transition hover:border-[var(--accent)] disabled:opacity-40"
          onClick={() => onReact(emoji)}
          aria-label={`Send ${emoji} reaction`}
        >
          {emoji}
        </button>
      ))}
    </div>
  );
}
