import { apiRequest } from "@/lib/api/client";
import type {
  MatchImportResult,
  PointsStandings,
  TeamLeadership,
} from "@/lib/api/types";

export function getPointsStandings(
  auctionId: number,
): Promise<PointsStandings> {
  return apiRequest<PointsStandings>(`/api/v1/auctions/${auctionId}/points`, {
    auth: false,
  });
}

export function importMatchPoints(
  auctionId: number,
  file: File,
  hostKey?: string,
): Promise<MatchImportResult> {
  const form = new FormData();
  form.append("file", file);
  return apiRequest<MatchImportResult>(
    `/api/v1/auctions/${auctionId}/points/import`,
    { formData: form, hostKey },
  );
}

export function setTeamLeadership(
  auctionId: number,
  body: {
    captain_player_id: number | null;
    vice_captain_player_id: number | null;
  },
  teamKey?: string,
): Promise<TeamLeadership> {
  return apiRequest<TeamLeadership>(
    `/api/v1/auctions/${auctionId}/points/leadership`,
    { method: "PUT", body, teamKey },
  );
}
