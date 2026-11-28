/** Resolve a visual theme slug from auction state or tournament metadata. */

export function themeFromNotesAndName(
  name?: string | null,
  notes?: string | null,
): string | null {
  const catalog = notes?.match(/local catalog #(\d+)/i);
  if (catalog?.[1] === "2026004") return "bbl";
  const label = (name ?? "").toLowerCase();
  if (label.includes("bbl") || label.includes("big bash")) return "bbl";
  return null;
}
