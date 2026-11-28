import { apiRequest } from "@/lib/api/client";
import type {
  Player,
  PlayerOrderMode,
  PlayerRole,
  Team,
  Tournament,
} from "@/lib/api/types";

export interface RoomTeam {
  id: number;
  name: string;
  short_code: string;
  owner_username: string | null;
  budget_remaining: number;
  squad_count: number;
}

export interface Room {
  room_code: string;
  tournament: Tournament;
  auction_id: number;
  auction_status: string;
  is_host: boolean;
  my_team: Team | null;
  teams: RoomTeam[];
  player_count: number;
  players: Player[];
}

export interface RoomSummary {
  room_code: string;
  name: string;
  auction_id: number;
  auction_status: string;
  is_host: boolean;
  team_name: string | null;
  team_count: number;
  player_count: number;
}

export interface CreateRoomOptions {
  name?: string;
  player_order_mode?: PlayerOrderMode;
  role_order?: PlayerRole[];
  default_budget?: number;
  default_base_price?: number;
  bid_increment?: number;
  hold_seconds?: number;
  max_squad_size?: number;
}

export function listMyRooms() {
  return apiRequest<RoomSummary[]>("/api/v1/rooms");
}

export function createRoom(
  catalogCompetitionId: number,
  options: CreateRoomOptions = {},
) {
  return apiRequest<Room>("/api/v1/rooms", {
    body: {
      catalog_competition_id: catalogCompetitionId,
      ...(options.name ? { name: options.name } : {}),
      ...(options.player_order_mode
        ? { player_order_mode: options.player_order_mode }
        : {}),
      ...(options.role_order ? { role_order: options.role_order } : {}),
      ...(options.default_budget ? { default_budget: options.default_budget } : {}),
      ...(options.default_base_price
        ? { default_base_price: options.default_base_price }
        : {}),
      ...(options.bid_increment ? { bid_increment: options.bid_increment } : {}),
      ...(options.hold_seconds ? { hold_seconds: options.hold_seconds } : {}),
      ...(options.max_squad_size ? { max_squad_size: options.max_squad_size } : {}),
    },
  });
}

export function createCustomRoomFromFile(
  file: File,
  options: {
    name: string;
    player_order_mode?: PlayerOrderMode;
    role_order?: PlayerRole[];
  },
) {
  const form = new FormData();
  form.append("file", file);
  form.append("name", options.name);
  if (options.player_order_mode) {
    form.append("player_order_mode", options.player_order_mode);
  }
  if (options.role_order) {
    form.append("role_order", JSON.stringify(options.role_order));
  }
  return apiRequest<Room>("/api/v1/rooms/custom/import", {
    formData: form,
  });
}

export function joinRoom(roomCode: string, teamName: string) {
  return apiRequest<Room>("/api/v1/rooms/join", {
    body: { room_code: roomCode, team_name: teamName },
  });
}

export function getRoom(roomCode: string) {
  return apiRequest<Room>(`/api/v1/rooms/${roomCode}`);
}

export function removeRoomTeam(roomCode: string, teamId: number) {
  return apiRequest<Room>(`/api/v1/rooms/${roomCode}/teams/${teamId}`, {
    method: "DELETE",
  });
}
