"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, useTransition, type FormEvent } from "react";

import { useAuthUser } from "@/features/auth/components/AuthPanel";
import { createCustomRoomFromFile } from "@/features/rooms/api";
import { ApiError } from "@/lib/api/client";
import type { PlayerOrderMode, PlayerRole } from "@/lib/api/types";
import { formatRole } from "@/shared/lib/format";
import { Button } from "@/shared/ui/Button";
import { Field } from "@/shared/ui/Field";
import { Input } from "@/shared/ui/Input";

const DEFAULT_ROLE_ORDER: PlayerRole[] = ["bat", "ar", "wk", "bowl"];

const TEMPLATE_CSV = `name,role,base_price,squad_name,nationality,sort_order
Virat Kohli,bat,1,RCB,India,1
Jasprit Bumrah,bowl,1,MI,India,2
Hardik Pandya,ar,1,MI,India,3
Rishabh Pant,wk,1,DC,India,4
`;

export function CustomPlayerImportForm() {
  const router = useRouter();
  const { user } = useAuthUser();
  const [name, setName] = useState("Friends auction");
  const [file, setFile] = useState<File | null>(null);
  const [orderMode, setOrderMode] = useState<PlayerOrderMode>("random");
  const [roleOrder, setRoleOrder] = useState<PlayerRole[]>(DEFAULT_ROLE_ORDER);
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  function moveRole(index: number, direction: -1 | 1) {
    setRoleOrder((current) => {
      const next = [...current];
      const target = index + direction;
      if (target < 0 || target >= next.length) return current;
      [next[index], next[target]] = [next[target], next[index]];
      return next;
    });
  }

  function downloadTemplate() {
    const blob = new Blob([TEMPLATE_CSV], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "criclot-players-template.csv";
    anchor.click();
    URL.revokeObjectURL(url);
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!file) {
      setError("Choose a CSV or Excel (.xlsx) file");
      return;
    }
    if (!user) {
      router.push("/login?next=/create/custom");
      return;
    }
    setError(null);
    startTransition(async () => {
      try {
        const room = await createCustomRoomFromFile(file, {
          name: name.trim() || "Custom auction",
          player_order_mode: orderMode,
          role_order: orderMode === "by_role" ? roleOrder : undefined,
        });
        router.push(`/rooms/${room.room_code}`);
      } catch (err) {
        setError(
          err instanceof ApiError ? err.message : "Could not import players",
        );
      }
    });
  }

  return (
    <form onSubmit={onSubmit} className="mx-auto mt-8 max-w-xl space-y-5">
      <Field label="Room name">
        <Input
          required
          minLength={2}
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
      </Field>

      <Field label="Player list (.csv or .xlsx)">
        <Input
          required
          type="file"
          accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
        />
      </Field>

      <p className="text-sm text-[var(--muted)]">
        Columns:{" "}
        <span className="text-[var(--cream)]">
          name, role, base_price, squad_name, nationality, sort_order
        </span>
        . Only <span className="text-[var(--cream)]">name</span> is required.{" "}
        <button
          type="button"
          className="text-[var(--accent)] underline"
          onClick={downloadTemplate}
        >
          Download CSV template
        </button>
      </p>

      <fieldset className="space-y-3 rounded-xl border border-[var(--line)] px-4 py-3">
        <legend className="px-1 text-xs uppercase tracking-[0.2em] text-[var(--muted)]">
          Auction order
        </legend>
        <label className="flex items-center gap-2 text-sm text-[var(--cream)]">
          <input
            type="radio"
            name="order"
            checked={orderMode === "random"}
            onChange={() => setOrderMode("random")}
          />
          Random
        </label>
        <label className="flex items-center gap-2 text-sm text-[var(--cream)]">
          <input
            type="radio"
            name="order"
            checked={orderMode === "by_role"}
            onChange={() => setOrderMode("by_role")}
          />
          By role preference
        </label>
        {orderMode === "by_role" && (
          <ul className="space-y-1.5 pt-1">
            {roleOrder.map((role, index) => (
              <li
                key={role}
                className="flex items-center justify-between gap-2 text-sm"
              >
                <span className="text-[var(--cream)]">{formatRole(role)}</span>
                <span className="flex gap-1">
                  <Button
                    type="button"
                    variant="secondary"
                    className="!px-2 !py-1 text-xs"
                    disabled={index === 0}
                    onClick={() => moveRole(index, -1)}
                  >
                    ↑
                  </Button>
                  <Button
                    type="button"
                    variant="secondary"
                    className="!px-2 !py-1 text-xs"
                    disabled={index === roleOrder.length - 1}
                    onClick={() => moveRole(index, 1)}
                  >
                    ↓
                  </Button>
                </span>
              </li>
            ))}
          </ul>
        )}
      </fieldset>

      <Button type="submit" disabled={pending}>
        {pending ? "Creating room…" : "Create room from list"}
      </Button>
      {error && <p className="text-sm text-[var(--danger)]">{error}</p>}
      <p className="text-sm text-[var(--muted)]">
        Prefer a seeded league?{" "}
        <Link href="/catalog" className="text-[var(--accent)] underline">
          Browse catalog
        </Link>
      </p>
    </form>
  );
}
