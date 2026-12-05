import { apiRequest } from "@/lib/api/client";
import type {
  AuctionCreated,
  AuctionSeat,
  AuctionState,
  Player,
  Team,
  Tournament,
  TournamentDetail,
} from "@/lib/api/types";

export function createTournament(body: {
  name: string;
  default_budget?: number;
  bid_increment?: number;
  default_base_price?: number;
  hold_seconds?: number;
  max_squad_size?: number;
}): Promise<Tournament> {
  return apiRequest<Tournament>("/api/v1/tournaments", { body });
}

export function getTournament(
  id: number,
  hostKey?: string | null,
): Promise<TournamentDetail> {
  return apiRequest<TournamentDetail>(`/api/v1/tournaments/${id}`, {
    hostKey: hostKey ?? undefined,
  });
}

export function addTeam(
  tournamentId: number,
  hostKey: string,
  body: { name: string; short_code: string; budget_total?: number },
): Promise<Team> {
  return apiRequest<Team>(`/api/v1/tournaments/${tournamentId}/teams`, {
    body,
    hostKey,
  });
}

export function addPlayers(
  tournamentId: number,
  hostKey: string,
  players: Array<{
    name: string;
    role?: string;
    base_price?: number;
    sort_order?: number;
    squad_name?: string;
    nationality?: string;
  }>,
): Promise<Player[]> {
  return apiRequest<Player[]>(`/api/v1/tournaments/${tournamentId}/players`, {
    body: { players },
    hostKey,
  });
}

export interface PlayerImportResult {
  imported: number;
  players: Player[];
  skipped: string[];
}

export function importPlayersFile(
  tournamentId: number,
  file: File,
  hostKey?: string,
): Promise<PlayerImportResult> {
  const form = new FormData();
  form.append("file", file);
  return apiRequest<PlayerImportResult>(
    `/api/v1/tournaments/${tournamentId}/players/import`,
    { formData: form, hostKey },
  );
}

export function createAuction(
  tournamentId: number,
  hostKey?: string,
): Promise<AuctionCreated> {
  return apiRequest<AuctionCreated>(
    `/api/v1/tournaments/${tournamentId}/auction`,
    { method: "POST", hostKey },
  );
}

export function getAuctionState(auctionId: number): Promise<AuctionState> {
  return apiRequest<AuctionState>(`/api/v1/auctions/${auctionId}`);
}

export function getAuctionSeat(auctionId: number): Promise<AuctionSeat> {
  return apiRequest<AuctionSeat>(`/api/v1/auctions/${auctionId}/seat`);
}

export function startAuction(
  auctionId: number,
  hostKey?: string,
): Promise<AuctionState> {
  return apiRequest<AuctionState>(`/api/v1/auctions/${auctionId}/start`, {
    method: "POST",
    hostKey,
  });
}

export function pauseAuction(
  auctionId: number,
  auth:
    | string
    | { hostKey?: string; teamKey?: string; asHost?: boolean } = {},
): Promise<AuctionState> {
  const opts =
    typeof auth === "string"
      ? { teamKey: auth }
      : {
          hostKey: auth.hostKey,
          teamKey: auth.teamKey,
          asHost: auth.asHost,
        };
  const query = opts.asHost ? "?as_host=true" : "";
  return apiRequest<AuctionState>(
    `/api/v1/auctions/${auctionId}/pause${query}`,
    {
      method: "POST",
      hostKey: opts.hostKey,
      teamKey: opts.teamKey,
    },
  );
}

export function resumeAuction(
  auctionId: number,
  auth: { hostKey?: string; teamKey?: string; asHost?: boolean } = {},
): Promise<AuctionState> {
  const query = auth.asHost ? "?as_host=true" : "";
  return apiRequest<AuctionState>(
    `/api/v1/auctions/${auctionId}/resume${query}`,
    {
      method: "POST",
      hostKey: auth.hostKey,
      teamKey: auth.teamKey,
    },
  );
}

export function settleLot(
  auctionId: number,
  hostKey?: string,
): Promise<AuctionState> {
  return apiRequest<AuctionState>(`/api/v1/auctions/${auctionId}/settle`, {
    method: "POST",
    hostKey,
  });
}

export function reauctionUnsold(
  auctionId: number,
  hostKey?: string,
): Promise<AuctionState> {
  return apiRequest<AuctionState>(
    `/api/v1/auctions/${auctionId}/reauction-unsold`,
    {
      method: "POST",
      hostKey,
    },
  );
}

export function nominateLot(
  auctionId: number,
  lotId: number,
  hostKey?: string,
): Promise<AuctionState> {
  return apiRequest<AuctionState>(`/api/v1/auctions/${auctionId}/nominate`, {
    method: "POST",
    body: { lot_id: lotId },
    hostKey,
  });
}

export function skipQueuedLot(
  auctionId: number,
  lotId: number,
  hostKey?: string,
): Promise<AuctionState> {
  return apiRequest<AuctionState>(
    `/api/v1/auctions/${auctionId}/skip-queued`,
    {
      method: "POST",
      body: { lot_id: lotId },
      hostKey,
    },
  );
}

export function skipAllQueued(
  auctionId: number,
  hostKey?: string,
): Promise<AuctionState> {
  return apiRequest<AuctionState>(
    `/api/v1/auctions/${auctionId}/skip-all-queued`,
    {
      method: "POST",
      hostKey,
    },
  );
}

export function reorderQueue(
  auctionId: number,
  lotIds: number[],
  hostKey?: string,
): Promise<AuctionState> {
  return apiRequest<AuctionState>(
    `/api/v1/auctions/${auctionId}/reorder-queue`,
    {
      method: "POST",
      body: { lot_ids: lotIds },
      hostKey,
    },
  );
}

export function passLot(
  auctionId: number,
  teamKey?: string,
): Promise<AuctionState> {
  return apiRequest<AuctionState>(`/api/v1/auctions/${auctionId}/pass`, {
    body: {},
    teamKey,
  });
}

export function placeBid(
  auctionId: number,
  amount?: number,
  teamKey?: string,
): Promise<AuctionState> {
  return apiRequest<AuctionState>(`/api/v1/auctions/${auctionId}/bids`, {
    body: amount !== undefined ? { amount } : {},
    teamKey,
  });
}
