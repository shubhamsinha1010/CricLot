import type { Player, Tournament } from "@/lib/api/types";

export interface CatalogCompetition {
  id: number;
  title: string;
  abbreviation: string | null;
  category: string | null;
  status: string | null;
  season: string | null;
  date_start: string | null;
  date_end: string | null;
  total_matches: number | null;
  game_format: string | null;
}

export interface CatalogPlayer {
  external_id: number;
  name: string;
  short_name: string | null;
  role: string;
  nationality: string | null;
  fantasy_rating: number | null;
  suggested_base_price: number;
  team_name: string | null;
  team_abbr: string | null;
}

export interface CatalogCompetitionDetail extends CatalogCompetition {
  squad_count: number;
  player_count: number;
  players: CatalogPlayer[];
  has_fixtures?: boolean;
}

export interface CatalogFixture {
  id: number;
  match_number: number;
  stage: string;
  starts_at: string;
  venue: string;
  home_team: string | null;
  away_team: string | null;
  home_abbr: string | null;
  away_abbr: string | null;
  label: string;
}

export interface CatalogFixturesResponse {
  competition_id: number;
  title: string;
  source: string | null;
  teams: { name: string; abbr: string }[];
  fixtures: CatalogFixture[];
}

export interface ImportCompetitionResult {
  tournament: Tournament;
  players: Player[];
  source_competition_id: number;
  source_title: string;
  imported_at: string;
}
