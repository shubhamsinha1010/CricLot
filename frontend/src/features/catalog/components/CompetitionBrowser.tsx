"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { listCompetitions } from "@/features/catalog/api";
import type { CatalogCompetition } from "@/features/catalog/types";
import { ApiError } from "@/lib/api/client";

export function CompetitionBrowser({
  initialItems,
}: {
  initialItems?: CatalogCompetition[];
}) {
  const [items, setItems] = useState<CatalogCompetition[]>(initialItems ?? []);
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<"all" | "international" | "domestic">(
    "all",
  );
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(!initialItems);

  useEffect(() => {
    // Always refresh from the API so a newly added league shows up even when
    // the RSC payload was cached (Next revalidate window).
    let cancelled = false;
    if (!initialItems?.length) setLoading(true);
    listCompetitions()
      .then((data) => {
        if (!cancelled) {
          setItems(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (!cancelled && !initialItems?.length) {
          setError(err instanceof ApiError ? err.message : "Failed to load leagues");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [initialItems]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return items.filter((item) => {
      if (category !== "all" && item.category !== category) return false;
      if (!q) return true;
      return (
        item.title.toLowerCase().includes(q) ||
        (item.abbreviation ?? "").toLowerCase().includes(q) ||
        (item.season ?? "").toLowerCase().includes(q)
      );
    });
  }, [items, query, category]);

  if (loading) {
    return <p className="text-[var(--muted)]">Loading cricket leagues…</p>;
  }
  if (error) {
    return <p className="text-[var(--danger)]">{error}</p>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search IPL, Champions Trophy, Ashes…"
          className="w-full max-w-md rounded-md border border-[var(--line)] bg-[var(--panel-deep)] px-3 py-2.5 text-[var(--cream)] outline-none focus:border-[var(--accent)]"
        />
        <div className="flex gap-2">
          {(["all", "international", "domestic"] as const).map((value) => (
            <button
              key={value}
              type="button"
              onClick={() => setCategory(value)}
              className={`rounded-md px-3 py-2 text-sm capitalize ${
                category === value
                  ? "bg-[var(--accent)] text-[var(--ink)]"
                  : "border border-[var(--line)] text-[var(--muted)]"
              }`}
            >
              {value}
            </button>
          ))}
        </div>
      </div>

      <p className="text-sm text-[var(--muted)]">
        {filtered.length} league{filtered.length === 1 ? "" : "s"} ready to
        import — curated player pools for auction (no third-party API required).
      </p>

      <ul className="grid gap-3 md:grid-cols-2">
        {filtered.map((item) => (
          <li key={item.id}>
            <Link
              href={`/catalog/${item.id}`}
              className="block rounded-xl border border-[var(--line)] bg-[var(--panel)] p-5 transition hover:border-[var(--accent)]"
            >
              <div className="flex items-start justify-between gap-3">
                <h2 className="font-display text-2xl text-[var(--cream)]">
                  {item.title}
                </h2>
                <span className="text-xs uppercase tracking-wider text-[var(--accent)]">
                  {item.category ?? "league"}
                </span>
              </div>
              <p className="mt-2 text-sm text-[var(--muted)]">
                {[item.season, item.status, item.date_start]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
