import type { BidRead } from "@/lib/api/types";
import { formatUnits } from "@/shared/lib/format";

export function RecentBidsList({
  bids,
  highlightTeamId,
  emptyLabel = "No bids on this player yet.",
}: {
  bids: BidRead[];
  highlightTeamId?: number;
  emptyLabel?: string;
}) {
  if (bids.length === 0) {
    return (
      <div className="flex items-center rounded-xl border border-dashed border-[var(--line)] px-4 py-5 text-sm text-[var(--muted)]">
        {emptyLabel}
      </div>
    );
  }

  return (
    <div>
      <p className="text-xs uppercase tracking-[0.2em] text-[var(--muted)]">
        Recent bids
      </p>
      <ul className="mt-3 space-y-2">
        {bids.slice(0, 6).map((bid, index) => {
          const mine = highlightTeamId != null && bid.team_id === highlightTeamId;
          const latest = index === 0;
          return (
            <li
              key={bid.id}
              className={`flex items-baseline justify-between gap-2 border-b border-[var(--line)] pb-2 text-sm ${
                latest ? "bid-flash" : ""
              }`}
            >
              <span className={mine ? "text-[var(--accent)]" : "text-[var(--muted)]"}>
                {bid.team_name ?? `Team ${bid.team_id}`}
                {mine ? " · you" : ""}
                {latest ? (
                  <span className="ml-2 text-[10px] uppercase tracking-wide text-[var(--cream)]">
                    Latest
                  </span>
                ) : null}
              </span>
              <span
                className={
                  mine ? "text-[var(--accent)]" : "text-[var(--cream)]"
                }
              >
                {formatUnits(bid.amount)}
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
