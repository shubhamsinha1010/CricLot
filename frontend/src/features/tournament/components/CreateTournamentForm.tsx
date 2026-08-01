"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, useTransition, type FormEvent } from "react";

import { createTournament } from "@/features/tournament/api";
import { ApiError } from "@/lib/api/client";
import { Button } from "@/shared/ui/Button";
import { Field } from "@/shared/ui/Field";
import { Input } from "@/shared/ui/Input";

const HOST_KEY_STORAGE = "cric-auction:host-keys";

export function persistHostKey(tournamentId: number, hostKey: string) {
  if (typeof window === "undefined") return;
  const raw = window.localStorage.getItem(HOST_KEY_STORAGE);
  const map = raw ? (JSON.parse(raw) as Record<string, string>) : {};
  map[String(tournamentId)] = hostKey;
  window.localStorage.setItem(HOST_KEY_STORAGE, JSON.stringify(map));
}

export function readHostKey(tournamentId: number): string | null {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(HOST_KEY_STORAGE);
  if (!raw) return null;
  const map = JSON.parse(raw) as Record<string, string>;
  return map[String(tournamentId)] ?? null;
}

export function CreateTournamentForm() {
  const router = useRouter();
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    startTransition(async () => {
      try {
        const tournament = await createTournament({
          name,
          hold_seconds: 30,
          default_budget: 200,
          bid_increment: 1,
          default_base_price: 1,
          max_squad_size: 13,
        });
        if (tournament.host_key) {
          persistHostKey(tournament.id, tournament.host_key);
        }
        router.push(`/tournaments/${tournament.id}`);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Could not create");
      }
    });
  }

  return (
    <form onSubmit={onSubmit} className="mx-auto mt-10 max-w-md space-y-4">
      <Field label="Tournament name">
        <Input
          required
          minLength={2}
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Friday Night League"
        />
      </Field>
      <Button type="submit" disabled={pending || name.trim().length < 2}>
        {pending ? "Creating…" : "Create tournament"}
      </Button>
      {error && <p className="text-sm text-[var(--danger)]">{error}</p>}
      <p className="text-sm text-[var(--muted)]">
        Defaults: 30s timer · 20,000 budget · increment 20
      </p>
      <p className="text-sm text-[var(--muted)]">
        Already have an id? Open{" "}
        <Link className="text-[var(--accent)] underline" href="/tournaments/1">
          /tournaments/&lt;id&gt;
        </Link>
      </p>
    </form>
  );
}
