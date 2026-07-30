"use client";

import { useState } from "react";

import {
  exportResultsCsv,
  exportResultsPdf,
} from "@/features/auction/lib/exportResults";
import type { AuctionState } from "@/lib/api/types";
import { Button } from "@/shared/ui/Button";

export function ExportResultsButtons({ state }: { state: AuctionState }) {
  const [message, setMessage] = useState<string | null>(null);

  function run(kind: "csv" | "pdf") {
    try {
      if (kind === "csv") {
        exportResultsCsv(state);
        setMessage("CSV downloaded");
      } else {
        exportResultsPdf(state);
        setMessage("Print dialog opened — choose Save as PDF");
      }
    } catch {
      setMessage(
        kind === "pdf"
          ? "Could not open print preview — allow popups and try again"
          : "Export failed",
      );
    }
  }

  return (
    <div className="flex flex-col items-stretch gap-2 sm:items-end">
      <div className="flex flex-wrap gap-2">
        <Button
          variant="secondary"
          type="button"
          onClick={() => run("csv")}
          className="!px-3 !py-2 text-xs"
        >
          Download CSV
        </Button>
        <Button
          variant="secondary"
          type="button"
          onClick={() => run("pdf")}
          className="!px-3 !py-2 text-xs"
        >
          Export PDF
        </Button>
      </div>
      {message && (
        <p className="text-xs text-[var(--muted)] sm:text-right">{message}</p>
      )}
    </div>
  );
}
