export function formatUnits(value: number): string {
  return `${new Intl.NumberFormat("en-IN").format(value)}L`;
}

const ROLE_LABELS: Record<string, string> = {
  bat: "Batter",
  bowl: "Bowler",
  ar: "All-rounder",
  wk: "Wicket-keeper",
};

export function formatRole(role: string): string {
  return ROLE_LABELS[role.toLowerCase()] ?? role.toUpperCase();
}

export function formatRoleOrder(roleOrder: string | undefined): string {
  if (!roleOrder) return "";
  return roleOrder
    .split(",")
    .map((role) => formatRole(role.trim()))
    .filter(Boolean)
    .join(" → ");
}

export function secondsLabel(ms: number): string {
  const total = Math.ceil(ms / 1000);
  const m = Math.floor(total / 60);
  const s = total % 60;
  return m > 0 ? `${m}:${s.toString().padStart(2, "0")}` : `${s}s`;
}

const AUCTION_STATUS_LABEL: Record<string, string> = {
  pending: "Waiting",
  live: "Live",
  paused: "Paused",
  completed: "Finished",
};

export function formatAuctionStatus(status: string): string {
  return AUCTION_STATUS_LABEL[status] ?? status;
}
