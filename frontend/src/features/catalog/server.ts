import { getApiBaseUrl } from "@/lib/config";
import type {
  CatalogCompetition,
  CatalogCompetitionDetail,
  CatalogFixturesResponse,
} from "@/features/catalog/types";

/** Keep in sync with features/catalog/api.ts — avoid importing the client api module here. */
export const HUNDRED_MEN_COMPETITION_ID = 2026002;

function apiBase(): string {
  return getApiBaseUrl() || "http://127.0.0.1:8000";
}

/** Server-side catalog fetch for RSC pages (no browser auth token). */
export async function listCompetitionsServer(): Promise<CatalogCompetition[]> {
  const res = await fetch(`${apiBase()}/api/v1/catalog/competitions`, {
    // Catalog JSON can change without a deploy; keep SSR fresh.
    next: { revalidate: 30 },
  });
  if (!res.ok) {
    throw new Error(`Catalog fetch failed (${res.status})`);
  }
  return (await res.json()) as CatalogCompetition[];
}

export async function getCompetitionServer(
  competitionId: number,
): Promise<CatalogCompetitionDetail> {
  const res = await fetch(
    `${apiBase()}/api/v1/catalog/competitions/${competitionId}`,
    { next: { revalidate: 300 } },
  );
  if (!res.ok) {
    throw new Error(`Competition fetch failed (${res.status})`);
  }
  return (await res.json()) as CatalogCompetitionDetail;
}

export async function getCompetitionFixturesServer(
  competitionId: number,
): Promise<CatalogFixturesResponse> {
  const res = await fetch(
    `${apiBase()}/api/v1/catalog/competitions/${competitionId}/fixtures`,
    { next: { revalidate: 120 } },
  );
  if (!res.ok) {
    throw new Error(`Fixtures fetch failed (${res.status})`);
  }
  return (await res.json()) as CatalogFixturesResponse;
}

export async function loadHundredFixturesBundle(): Promise<{
  fixtures: CatalogFixturesResponse;
  detail: CatalogCompetitionDetail;
}> {
  const [fixtures, detail] = await Promise.all([
    getCompetitionFixturesServer(HUNDRED_MEN_COMPETITION_ID),
    getCompetitionServer(HUNDRED_MEN_COMPETITION_ID),
  ]);
  return { fixtures, detail };
}
