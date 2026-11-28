import { formatRole, formatUnits } from "@/shared/lib/format";
import type { AuctionState } from "@/lib/api/types";

const SHOWN = 3;

/** Next few players in the queue, so owners can plan their purse. */
export function UpNextStrip({ state }: { state: AuctionState }) {
  const queue = state.queued_lots ?? [];
  if (queue.length === 0 || state.status === "completed") return null;

  const next = queue.slice(0, SHOWN);
  const more = state.queued_remaining - next.length;

  return (
    <section
      aria-label="Up next"
      className="rounded-xl border border-[var(--line)] bg-[var(--panel-deep)]/70 px-4 py-3"
    >
      <p className="text-[10px] uppercase tracking-[0.22em] text-[var(--muted)]">
        Up next
      </p>
      <ol className="mt-2 grid gap-2 sm:grid-cols-3">
        {next.map((lot, index) => (
          <li
            key={lot.lot_id}
            className="rounded-lg border border-[var(--line)] px-3 py-2"
          >
            <p className="truncate text-sm text-[var(--cream)]">
              <span className="mr-1.5 text-[var(--muted)]">{index + 1}.</span>
              {lot.player.name}
            </p>
            <p className="mt-0.5 truncate text-xs text-[var(--muted)]">
              {formatRole(lot.player.role)}
              {lot.player.squad_name ? ` · ${lot.player.squad_name}` : ""} ·
              base {formatUnits(lot.opening_price)}
            </p>
          </li>
        ))}
      </ol>
      {more > 0 && (
        <p className="mt-2 text-xs text-[var(--muted)]">+{more} more waiting</p>
      )}
    </section>
  );
}
