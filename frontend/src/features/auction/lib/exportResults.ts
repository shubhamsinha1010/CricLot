import type { AuctionState } from "@/lib/api/types";
import { formatAuctionStatus, formatRole } from "@/shared/lib/format";

function csvEscape(value: string | number | null | undefined): string {
  const raw = value == null ? "" : String(value);
  if (/[",\n\r]/.test(raw)) {
    return `"${raw.replace(/"/g, '""')}"`;
  }
  return raw;
}

function csvRow(cells: Array<string | number | null | undefined>): string {
  return cells.map(csvEscape).join(",");
}

function slugify(value: string): string {
  return (
    value
      .trim()
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 48) || "auction"
  );
}

export function buildResultsCsv(state: AuctionState): string {
  const sold = state.sold_lots ?? [];
  const unsold = state.unsold_lots ?? [];
  const lines: string[] = [
    `# CricLot export — ${state.tournament_name}`,
    `# Status: ${formatAuctionStatus(state.status)} · sold ${state.sold_count} · unsold ${state.unsold_count}`,
    "",
    "## Sold",
    csvRow([
      "sequence",
      "player",
      "role",
      "franchise",
      "nationality",
      "team",
      "team_code",
      "price_lakh",
    ]),
  ];

  for (const lot of sold) {
    lines.push(
      csvRow([
        lot.sequence,
        lot.player.name,
        lot.player.role,
        lot.player.squad_name,
        lot.player.nationality,
        lot.team_name,
        lot.team_short_code,
        lot.sold_price,
      ]),
    );
  }

  lines.push("", "## Squads", csvRow([
    "team",
    "team_code",
    "player",
    "role",
    "franchise",
    "nationality",
    "price_lakh",
    "purse_remaining_lakh",
    "squad_count",
  ]));

  for (const team of [...state.teams].sort((a, b) =>
    a.name.localeCompare(b.name),
  )) {
    if (team.players.length === 0) {
      lines.push(
        csvRow([
          team.name,
          team.short_code,
          "",
          "",
          "",
          "",
          "",
          team.budget_remaining,
          team.squad_count,
        ]),
      );
      continue;
    }
    for (const player of team.players) {
      lines.push(
        csvRow([
          team.name,
          team.short_code,
          player.name,
          player.role,
          player.squad_name,
          player.nationality,
          player.sold_price,
          team.budget_remaining,
          team.squad_count,
        ]),
      );
    }
  }

  lines.push(
    "",
    "## Unsold",
    csvRow([
      "sequence",
      "player",
      "role",
      "franchise",
      "nationality",
      "base_price_lakh",
    ]),
  );

  for (const lot of unsold) {
    lines.push(
      csvRow([
        lot.sequence,
        lot.player.name,
        lot.player.role,
        lot.player.squad_name,
        lot.player.nationality,
        lot.opening_price,
      ]),
    );
  }

  lines.push("");
  return lines.join("\n");
}

export function resultsFilename(state: AuctionState, ext: "csv" | "pdf"): string {
  return `criclot-${slugify(state.tournament_name)}-results.${ext}`;
}

export function downloadTextFile(
  filename: string,
  contents: string,
  mime = "text/csv;charset=utf-8",
): void {
  const blob = new Blob([contents], { type: mime });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.rel = "noopener";
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function buildResultsHtml(state: AuctionState): string {
  const sold = state.sold_lots ?? [];
  const unsold = state.unsold_lots ?? [];
  const title = escapeHtml(state.tournament_name);

  const soldRows =
    sold.length === 0
      ? `<tr><td colspan="5">None sold yet</td></tr>`
      : sold
          .map(
            (lot) => `<tr>
              <td>${lot.sequence}</td>
              <td>${escapeHtml(lot.player.name)}<br/><span class="muted">${escapeHtml(formatRole(lot.player.role))}</span></td>
              <td>${escapeHtml(lot.team_short_code)} · ${escapeHtml(lot.team_name)}</td>
              <td>${lot.sold_price}L</td>
            </tr>`,
          )
          .join("");

  const squadSections = [...state.teams]
    .sort((a, b) => a.name.localeCompare(b.name))
    .map((team) => {
      const rows =
        team.players.length === 0
          ? `<tr><td colspan="3">No buys</td></tr>`
          : team.players
              .map(
                (player) => `<tr>
                  <td>${escapeHtml(player.name)}</td>
                  <td>${escapeHtml(formatRole(player.role))}</td>
                  <td>${player.sold_price}L</td>
                </tr>`,
              )
              .join("");
      return `<h3>${escapeHtml(team.short_code)} — ${escapeHtml(team.name)}
        <span class="muted">(${team.squad_count} players · ${team.budget_remaining}L left)</span></h3>
        <table><thead><tr><th>Player</th><th>Role</th><th>Price</th></tr></thead>
        <tbody>${rows}</tbody></table>`;
    })
    .join("");

  const unsoldRows =
    unsold.length === 0
      ? `<tr><td colspan="4">None unsold</td></tr>`
      : unsold
          .map(
            (lot) => `<tr>
              <td>${lot.sequence}</td>
              <td>${escapeHtml(lot.player.name)}</td>
              <td>${escapeHtml(formatRole(lot.player.role))}</td>
              <td>${lot.opening_price}L</td>
            </tr>`,
          )
          .join("");

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>${title} — CricLot results</title>
  <style>
    body { font-family: Georgia, "Times New Roman", serif; color: #111; margin: 32px; }
    h1 { font-size: 28px; margin: 0 0 4px; }
    h2 { font-size: 18px; margin: 28px 0 10px; border-bottom: 1px solid #ccc; padding-bottom: 4px; }
    h3 { font-size: 14px; margin: 18px 0 6px; }
    .meta { color: #555; font-size: 13px; margin-bottom: 24px; }
    .muted { color: #666; font-size: 12px; font-weight: normal; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; margin-bottom: 8px; }
    th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid #ddd; vertical-align: top; }
    th { background: #f3f3f3; font-weight: 600; }
    @media print {
      body { margin: 12mm; }
      h2 { break-after: avoid; }
      table { break-inside: avoid; }
    }
  </style>
</head>
<body>
  <h1>${title}</h1>
  <p class="meta">CricLot results · ${escapeHtml(formatAuctionStatus(state.status))}
    · ${state.sold_count} sold · ${state.unsold_count} unsold · ${state.teams.length} teams</p>

  <h2>Sold</h2>
  <table>
    <thead><tr><th>#</th><th>Player</th><th>Buyer</th><th>Price</th></tr></thead>
    <tbody>${soldRows}</tbody>
  </table>

  <h2>Squads</h2>
  ${squadSections || "<p class='meta'>No teams</p>"}

  <h2>Unsold</h2>
  <table>
    <thead><tr><th>#</th><th>Player</th><th>Role</th><th>Base</th></tr></thead>
    <tbody>${unsoldRows}</tbody>
  </table>
</body>
</html>`;
}

/** Opens a print dialog so the host can Save as PDF. */
export function exportResultsPdf(state: AuctionState): void {
  const html = buildResultsHtml(state);
  const popup = window.open("", "_blank", "noopener,noreferrer,width=900,height=700");
  if (!popup) {
    const frame = document.createElement("iframe");
    frame.setAttribute("aria-hidden", "true");
    frame.style.position = "fixed";
    frame.style.right = "0";
    frame.style.bottom = "0";
    frame.style.width = "0";
    frame.style.height = "0";
    frame.style.border = "0";
    document.body.appendChild(frame);
    const doc = frame.contentDocument;
    if (!doc) {
      frame.remove();
      throw new Error("Could not open print preview");
    }
    doc.open();
    doc.write(html);
    doc.close();
    const cleanup = () => setTimeout(() => frame.remove(), 500);
    frame.contentWindow?.addEventListener("afterprint", cleanup);
    setTimeout(() => {
      frame.contentWindow?.focus();
      frame.contentWindow?.print();
      cleanup();
    }, 100);
    return;
  }
  popup.document.open();
  popup.document.write(html);
  popup.document.close();
  setTimeout(() => {
    popup.focus();
    popup.print();
  }, 250);
}

export function exportResultsCsv(state: AuctionState): void {
  downloadTextFile(resultsFilename(state, "csv"), buildResultsCsv(state));
}
