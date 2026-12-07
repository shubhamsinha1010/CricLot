export type PlayerRole = "bat" | "bowl" | "ar" | "wk";
export type PlayerOrderMode = "random" | "by_role";
export type AuctionStatus = "pending" | "live" | "paused" | "completed";
export type LotStatus = "queued" | "open" | "sold" | "unsold";

export interface Tournament {
  id: number;
  name: string;
  host_key?: string | null;
  room_code?: string | null;
  default_budget: number;
  bid_increment: number;
  default_base_price: number;
  hold_seconds: number;
  max_squad_size: number;
  notes: string | null;
  player_order_mode?: PlayerOrderMode;
  role_order?: string;
}

export interface Team {
  id: number;
  tournament_id: number;
  name: string;
  short_code: string;
  access_key?: string | null;
  budget_total: number;
  budget_remaining: number;
  squad_count: number;
}

export interface Player {
  id: number;
  tournament_id: number;
  name: string;
  role: string;
  squad_name?: string | null;
  nationality?: string | null;
  base_price: number;
  sort_order: number;
  owned_by_team_id: number | null;
  sold_price: number | null;
}

export interface TournamentDetail extends Tournament {
  teams: Team[];
  players: Player[];
  auction_id: number | null;
  auction_status: AuctionStatus | null;
}

export interface BidRead {
  id: number;
  lot_id: number;
  team_id: number;
  team_name: string | null;
  amount: number;
  created_at: string;
}

export interface PlayerCareerStats {
  format: string;
  matches: number;
  runs: number;
  batting_average: number | null;
  strike_rate: number | null;
  wickets: number;
  economy: number | null;
}

export interface LotRead {
  id: number;
  sequence: number;
  status: LotStatus;
  opening_price: number;
  current_price: number;
  leading_team_id: number | null;
  sold_to_team_id: number | null;
  sold_price: number | null;
  ends_at: string | null;
  player: {
    id: number;
    name: string;
    role: string;
    base_price: number;
    squad_name?: string | null;
    nationality?: string | null;
  };
  recent_bids: BidRead[];
  passed_team_ids?: number[];
}

export interface SquadPlayer {
  id: number;
  name: string;
  role: string;
  sold_price: number;
  squad_name?: string | null;
  nationality?: string | null;
}

export interface TeamPublic {
  id: number;
  name: string;
  short_code: string;
  budget_total: number;
  budget_remaining: number;
  squad_count: number;
  slots_remaining: number;
  max_bid?: number | null;
  can_bid: boolean;
  pause_uses_remaining: number;
  captain_player_id?: number | null;
  vice_captain_player_id?: number | null;
  players: SquadPlayer[];
}

export interface AuctionState {
  auction_id: number;
  tournament_id: number;
  tournament_name: string;
  room_code?: string | null;
  /** UI skin, e.g. "bbl" for Big Bash League. */
  theme?: string | null;
  status: AuctionStatus;
  hold_seconds: number;
  bid_increment: number;
  max_squad_size: number;
  reserve_per_slot?: number;
  server_time: string;
  current_lot: LotRead | null;
  teams: TeamPublic[];
  queued_remaining: number;
  sold_count: number;
  unsold_count: number;
  sold_lots?: SoldLotResult[];
  unsold_lots?: UnsoldLotResult[];
  queued_lots?: QueuedLotRead[];
  can_reauction_unsold?: boolean;
  paused_by_team_id: number | null;
  pause_ends_at: string | null;
  lot_seconds_remaining: number | null;
  reveal_ends_at?: string | null;
}

export interface TeamBidCaps {
  id: number;
  max_bid: number | null;
  can_bid: boolean;
}

/** Slim WS payload for bid_placed — merge into local AuctionState. */
export interface BidPlacedPatch {
  server_time: string;
  current_lot: LotRead;
  teams: TeamBidCaps[];
}

export interface SoldLotResult {
  lot_id: number;
  sequence: number;
  player: LotRead["player"];
  team_id: number;
  team_name: string;
  team_short_code: string;
  sold_price: number;
}

export interface UnsoldLotResult {
  lot_id: number;
  sequence: number;
  player: LotRead["player"];
  opening_price: number;
}

export interface QueuedLotRead {
  lot_id: number;
  sequence: number;
  player: LotRead["player"];
  opening_price: number;
}

export interface AuctionCreated {
  id: number;
  tournament_id: number;
  status: AuctionStatus;
  lot_count: number;
}

export type AuctionRole = "host" | "team" | "display";

export interface AuctionSeat {
  auction_id: number;
  tournament_id: number;
  role: AuctionRole;
  is_host: boolean;
  team: Team | null;
}

export const AUCTION_REACTION_EMOJIS = [
  "🔥",
  "👏",
  "😱",
  "😂",
  "🏏",
  "⚡",
  "❤️",
  "🎉",
] as const;

export type AuctionReactionEmoji = (typeof AUCTION_REACTION_EMOJIS)[number];

export interface AuctionReaction {
  id: string;
  emoji: string;
  at: number;
}

export interface ChatMessage {
  id: string;
  text: string;
  name: string;
  at: number;
}

export type VoiceWsMessage =
  | {
      event: "voice";
      type: "join";
      peer_id: string;
      name?: string | null;
    }
  | {
      event: "voice";
      type: "leave";
      peer_id: string;
    }
  | {
      event: "voice";
      type: "signal";
      peer_id: string;
      to: string;
      data: {
        sdp?: RTCSessionDescriptionInit;
        candidate?: RTCIceCandidateInit | null;
      };
    };

export type WsMessage =
  | {
      event: "reaction";
      emoji: string;
      id: string;
      at?: number;
      state?: never;
    }
  | {
      event: "chat";
      id: string;
      text: string;
      name: string;
      at: number;
      state?: never;
    }
  | {
      event: "chat_history";
      messages: ChatMessage[];
      state?: never;
    }
  | {
      event: "bid_placed";
      patch: BidPlacedPatch;
      state?: never;
    }
  | VoiceWsMessage
  | {
      event: string;
      state: AuctionState;
    };

/** Post-auction fantasy points (Cricsheet imports). */
export interface MatchImportResult {
  match_id: number;
  title: string;
  played_on: string | null;
  matched: number;
  unmatched: string[];
  points_awarded: number;
}

export interface MatchSummary {
  id: number;
  title: string;
  played_on: string | null;
  source: string;
  player_count: number;
  points: number;
}

export interface PlayerPointsRow {
  player_id: number;
  name: string;
  role: string;
  base_points?: number;
  points: number;
  leadership?: string | null;
}

export interface TeamPointsRow {
  team_id: number;
  name: string;
  short_code: string;
  points: number;
  captain_player_id?: number | null;
  vice_captain_player_id?: number | null;
  players: PlayerPointsRow[];
}

export interface TeamLeadership {
  team_id: number;
  captain_player_id: number | null;
  vice_captain_player_id: number | null;
}

export interface PointsStandings {
  tournament_id: number;
  tournament_name: string;
  rules: Record<string, number>;
  matches: MatchSummary[];
  teams: TeamPointsRow[];
}

