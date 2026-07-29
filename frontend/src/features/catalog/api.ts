import { apiRequest } from "@/lib/api/client";
import type {
  CatalogCompetition,
  CatalogCompetitionDetail,
  CatalogFixturesResponse,
  ImportCompetitionResult,
} from "@/features/catalog/types";

export const HUNDRED_MEN_COMPETITION_ID = 2026002;

export function listCompetitions(): Promise<CatalogCompetition[]> {
  return apiRequest<CatalogCompetition[]>("/api/v1/catalog/competitions");
}

export function getCompetition(
  competitionId: number,
): Promise<CatalogCompetitionDetail> {
  return apiRequest<CatalogCompetitionDetail>(
    `/api/v1/catalog/competitions/${competitionId}`,
  );
}

export function getCompetitionFixtures(
  competitionId: number,
): Promise<CatalogFixturesResponse> {
  return apiRequest<CatalogFixturesResponse>(
    `/api/v1/catalog/competitions/${competitionId}/fixtures`,
  );
}

export function importCompetition(body: {
  competition_id: number;
  name?: string;
  use_suggested_base_prices?: boolean;
}): Promise<ImportCompetitionResult> {
  return apiRequest<ImportCompetitionResult>("/api/v1/catalog/import", {
    body,
  });
}
