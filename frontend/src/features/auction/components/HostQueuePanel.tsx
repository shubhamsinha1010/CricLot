"use client";

import {
  nominateLot,
  reorderQueue,
  skipAllQueued,
  skipQueuedLot,
} from "@/features/tournament/api";
import type { AuctionState, QueuedLotRead } from "@/lib/api/types";
import { formatRole, formatUnits } from "@/shared/lib/format";
import { Button } from "@/shared/ui/Button";

export function HostQueuePanel({
  auctionId,
  hostKey,
  state,
  pending,
  onAction,
}: {
  auctionId: number;
  hostKey?: string;
  state: AuctionState;
  pending: boolean;
  onAction: (action: () => Promise<unknown>, ok: string) => void;
}) {
  const queue = state.queued_lots ?? [];
  if (
    queue.length === 0 ||
    state.status === "completed" ||
    !(
      state.status === "pending" ||
      state.status === "live" ||
      state.status === "paused"
    )
  ) {
    return null;
  }

  function move(lotId: number, direction: -1 | 1) {
    const ids = queue.map((lot) => lot.lot_id);
    const index = ids.indexOf(lotId);
    const swap = index + direction;
    if (index < 0 || swap < 0 || swap >= ids.length) return;
    const next = [...ids];
    [next[index], next[swap]] = [next[swap], next[index]];
    onAction(
      () => reorderQueue(auctionId, next, hostKey),
      direction < 0 ? "Moved up in queue" : "Moved down in queue",
    );
  }

  return (
    <div className="mt-4 border-t border-[var(--line)] pt-4">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <p className="text-xs uppercase tracking-[0.2em] text-[var(--muted)]">
            Upcoming queue
          </p>
          <p className="mt-1 text-sm text-[var(--cream)]">
            Make next, skip, or reorder players before they hit the block.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <p className="text-sm text-[var(--muted)]">{queue.length} waiting</p>
          <Button
            variant="danger"
            disabled={pending}
            className="!px-3 !py-1.5 text-xs"
            onClick={() => {
              if (
                !window.confirm(
                  `Skip all ${queue.length} waiting players as unsold? The current lot (if any) stays.`,
                )
              ) {
                return;
              }
              onAction(
                () => skipAllQueued(auctionId, hostKey),
                `Skipped ${queue.length} players (unsold)`,
              );
            }}
          >
            Skip all
          </Button>
        </div>
      </div>
      <ul className="mt-3 max-h-64 space-y-2 overflow-y-auto pr-1">
        {queue.map((lot, index) => (
          <QueueRow
            key={lot.lot_id}
            lot={lot}
            index={index}
            isNext={index === 0}
            isLast={index === queue.length - 1}
            pending={pending}
            onNominate={() =>
              onAction(
                () => nominateLot(auctionId, lot.lot_id, hostKey),
                `${lot.player.name} is next`,
              )
            }
            onSkip={() =>
              onAction(
                () => skipQueuedLot(auctionId, lot.lot_id, hostKey),
                `${lot.player.name} skipped (unsold)`,
              )
            }
            onMoveUp={() => move(lot.lot_id, -1)}
            onMoveDown={() => move(lot.lot_id, 1)}
          />
        ))}
      </ul>
    </div>
  );
}

function QueueRow({
  lot,
  index,
  isNext,
  isLast,
  pending,
  onNominate,
  onSkip,
  onMoveUp,
  onMoveDown,
}: {
  lot: QueuedLotRead;
  index: number;
  isNext: boolean;
  isLast: boolean;
  pending: boolean;
  onNominate: () => void;
  onSkip: () => void;
  onMoveUp: () => void;
  onMoveDown: () => void;
}) {
  return (
    <li className="flex flex-wrap items-center gap-2 rounded-xl border border-[var(--line)] bg-[var(--bg)]/40 px-3 py-2">
      <div className="min-w-0 flex-1">
        <p className="truncate font-medium text-[var(--cream)]">
          <span className="mr-2 text-[var(--muted)]">{index + 1}.</span>
          {lot.player.name}
          {isNext && (
            <span className="ml-2 text-xs uppercase tracking-wider text-[var(--accent)]">
              Next
            </span>
          )}
        </p>
        <p className="truncate text-xs text-[var(--muted)]">
          {formatRole(lot.player.role)}
          {lot.player.squad_name ? ` · ${lot.player.squad_name}` : ""}
          {" · "}
          {formatUnits(lot.opening_price)}
        </p>
      </div>
      <div className="flex flex-wrap items-center gap-1.5">
        <Button
          variant="secondary"
          disabled={pending || isNext}
          onClick={onNominate}
          className="!px-2.5 !py-1.5 text-xs"
        >
          Make next
        </Button>
        <Button
          variant="secondary"
          disabled={pending || index === 0}
          onClick={onMoveUp}
          className="!px-2.5 !py-1.5 text-xs"
          aria-label={`Move ${lot.player.name} up`}
        >
          ↑
        </Button>
        <Button
          variant="secondary"
          disabled={pending || isLast}
          onClick={onMoveDown}
          className="!px-2.5 !py-1.5 text-xs"
          aria-label={`Move ${lot.player.name} down`}
        >
          ↓
        </Button>
        <Button
          variant="danger"
          disabled={pending}
          onClick={onSkip}
          className="!px-2.5 !py-1.5 text-xs"
        >
          Skip
        </Button>
      </div>
    </li>
  );
}
