"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, useTransition } from "react";

import {
  addTeam,
  createAuction,
  getTournament,
  importPlayersFile,
} from "@/features/tournament/api";
import {
  persistHostKey,
  readHostKey,
} from "@/features/tournament/components/CreateTournamentForm";
import { ApiError } from "@/lib/api/client";
import type { TournamentDetail } from "@/lib/api/types";
import { formatUnits } from "@/shared/lib/format";
import { Button } from "@/shared/ui/Button";
import { Field } from "@/shared/ui/Field";
import { Input } from "@/shared/ui/Input";

function isCatalogTournament(detail: TournamentDetail) {
  return (
    !!detail.room_code ||
    (detail.notes?.includes("local catalog") ?? false)
  );
}

export function TournamentSetup({ tournamentId }: { tournamentId: number }) {
  const [detail, setDetail] = useState<TournamentDetail | null>(null);
  const [hostKey, setHostKey] = useState("");
  const [teamName, setTeamName] = useState("");
  const [shortCode, setShortCode] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();
  const [importFile, setImportFile] = useState<File | null>(null);

  const refresh = useCallback(async () => {
    const key = hostKey.trim() || readHostKey(tournamentId);
    const data = await getTournament(tournamentId, key);
    setDetail(data);
  }, [tournamentId, hostKey]);

  useEffect(() => {
    const stored = readHostKey(tournamentId);
    if (stored) setHostKey(stored);
  }, [tournamentId]);

  useEffect(() => {
    void refresh().catch((err) =>
      setMessage(err instanceof Error ? err.message : "Load failed"),
    );
  }, [refresh]);

  function withHost(action: (key: string) => Promise<void>, ok: string) {
    startTransition(async () => {
      try {
        if (!hostKey.trim()) {
          setMessage("Host key required");
          return;
        }
        persistHostKey(tournamentId, hostKey.trim());
        await action(hostKey.trim());
        await refresh();
        setMessage(ok);
      } catch (err) {
        setMessage(err instanceof ApiError ? err.message : "Request failed");
      }
    });
  }

  function onAddTeam(event: React.FormEvent) {
    event.preventDefault();
    withHost(
      async (key) => {
        await addTeam(tournamentId, key, {
          name: teamName,
          short_code: shortCode,
        });
        setTeamName("");
        setShortCode("");
      },
      "Team added",
    );
  }

  if (!detail) {
    return <p className="text-[var(--muted)]">Loading tournament…</p>;
  }

  const fromCatalog = isCatalogTournament(detail);

  return (
    <div className="space-y-10">
      <header className="space-y-2">
        <p className="text-xs uppercase tracking-[0.25em] text-[var(--accent)]">
          Setup
        </p>
        <h1 className="font-display text-5xl text-[var(--cream)]">
          {detail.name}
        </h1>
        <p className="text-[var(--muted)]">
          Budget {formatUnits(detail.default_budget)} · Hold {detail.hold_seconds}s ·
          Increment {detail.bid_increment}
        </p>
        {fromCatalog && detail.room_code && (
          <p className="text-sm text-[var(--muted)]">
            Room code{" "}
            <Link
              href={`/rooms/${detail.room_code}`}
              className="font-display text-xl tracking-[0.15em] text-[var(--accent)] underline"
            >
              {detail.room_code}
            </Link>{" "}
            — share this so players can join with a team name.
          </p>
        )}
      </header>

      {!fromCatalog && (
        <div className="rounded-xl border border-[var(--line)] bg-[var(--panel)] p-5 text-sm text-[var(--muted)]">
          For league auctions (e.g. The Hundred), use{" "}
          <Link href="/catalog" className="text-[var(--accent)] underline">
            Create room from a league
          </Link>{" "}
          — or{" "}
          <Link href="/create/custom" className="text-[var(--accent)] underline">
            import a CSV / Excel list
          </Link>{" "}
          into a new room. You can also upload into this blank tournament below.
        </div>
      )}

      <Field label="Host key (saved locally after first use)">
        <Input
          value={hostKey}
          onChange={(e) => setHostKey(e.target.value)}
          placeholder="Paste host_key from create response"
        />
      </Field>

      <section className="grid gap-8 lg:grid-cols-2">
        {!fromCatalog && (
          <form
            onSubmit={onAddTeam}
            className="space-y-3 rounded-xl border border-[var(--line)] bg-[var(--panel)] p-5"
          >
            <h2 className="font-display text-2xl text-[var(--cream)]">Add team</h2>
            <Field label="Name">
              <Input value={teamName} onChange={(e) => setTeamName(e.target.value)} required />
            </Field>
            <Field label="Short code">
              <Input
                value={shortCode}
                onChange={(e) => setShortCode(e.target.value)}
                maxLength={8}
                required
              />
            </Field>
            <Button type="submit" disabled={pending}>
              Add team
            </Button>
          </form>
        )}

        <div className="space-y-3 rounded-xl border border-[var(--line)] bg-[var(--panel)] p-5">
          <h2 className="font-display text-2xl text-[var(--cream)]">Player pool</h2>
          <p className="text-sm text-[var(--muted)]">
            {detail.players.length > 0
              ? `${detail.players.length} players ready for auction.`
              : "No players yet — import a CSV/Excel list or create a room from the catalog."}
          </p>
          {!fromCatalog && (
            <div className="space-y-2 border-t border-[var(--line)] pt-3">
              <Field label="Import players (.csv / .xlsx)">
                <Input
                  type="file"
                  accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                  onChange={(e) => setImportFile(e.target.files?.[0] ?? null)}
                />
              </Field>
              <Button
                type="button"
                variant="secondary"
                disabled={pending || !importFile}
                onClick={() =>
                  withHost(async (key) => {
                    if (!importFile) return;
                    const result = await importPlayersFile(
                      tournamentId,
                      importFile,
                      key,
                    );
                    setImportFile(null);
                    setMessage(
                      `Imported ${result.imported} players` +
                        (result.skipped.length
                          ? ` (${result.skipped.length} rows skipped)`
                          : ""),
                    );
                  }, "Players imported")
                }
              >
                Upload list
              </Button>
            </div>
          )}
          {detail.players.length > 0 && (
            <p className="text-xs text-[var(--muted)]">
              Showing first {Math.min(8, detail.players.length)} of{" "}
              {detail.players.length}
            </p>
          )}
          <ul className="max-h-48 space-y-1 overflow-auto text-sm">
            {detail.players.slice(0, 8).map((player) => (
              <li key={player.id} className="flex justify-between text-[var(--muted)]">
                <span className="text-[var(--cream)]">{player.name}</span>
                <span>{formatUnits(player.base_price)}</span>
              </li>
            ))}
          </ul>
        </div>
      </section>

      {!fromCatalog && (
        <section className="rounded-xl border border-[var(--line)] bg-[var(--panel)] p-5">
          <h2 className="font-display text-2xl text-[var(--cream)]">
            Teams ({detail.teams.length})
          </h2>
          <ul className="mt-4 space-y-3">
            {detail.teams.map((team) => (
              <li key={team.id} className="border-b border-[var(--line)] pb-3 text-sm">
                <p className="text-[var(--cream)]">
                  {team.short_code} — {team.name}
                </p>
                <p className="text-[var(--muted)]">
                  Budget {formatUnits(team.budget_remaining)}
                </p>
                {detail.auction_id && team.access_key && (
                  <Link
                    className="mt-1 inline-block text-[var(--accent)] underline"
                    href={`/auctions/${detail.auction_id}/team?teamId=${team.id}&teamKey=${encodeURIComponent(team.access_key)}`}
                  >
                    Open team console
                  </Link>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}

      {fromCatalog && detail.room_code && (
        <Link href={`/rooms/${detail.room_code}`}>
          <Button>Open auction room lobby</Button>
        </Link>
      )}

      {!fromCatalog && (
        <div className="flex flex-wrap gap-3">
          {!detail.auction_id ? (
            <Button
              disabled={pending || detail.players.length === 0 || detail.teams.length < 2}
              onClick={() =>
                withHost(async (key) => {
                  const auction = await createAuction(tournamentId, key);
                  window.location.href = `/auctions/${auction.id}/host?hostKey=${encodeURIComponent(key)}`;
                }, "Auction created")
              }
            >
              Create & open auction
            </Button>
          ) : (
            <>
              <Link
                href={`/auctions/${detail.auction_id}/host?hostKey=${encodeURIComponent(hostKey)}`}
              >
                <Button>Open host console</Button>
              </Link>
              <Link href={`/auctions/${detail.auction_id}/display`}>
                <Button variant="secondary">Open display board</Button>
              </Link>
            </>
          )}
        </div>
      )}
      {message && <p className="text-sm text-[var(--muted)]">{message}</p>}
    </div>
  );
}
