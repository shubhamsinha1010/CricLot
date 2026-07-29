import { apiRequest, persistAuth, type AuthUser } from "@/lib/api/client";

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: AuthUser;
}

export async function signup(username: string, password: string) {
  const result = await apiRequest<AuthResponse>("/api/v1/auth/signup", {
    body: { username, password },
    auth: false,
  });
  persistAuth(result.access_token, result.user);
  return result;
}

export async function login(username: string, password: string) {
  const result = await apiRequest<AuthResponse>("/api/v1/auth/login", {
    body: { username, password },
    auth: false,
  });
  persistAuth(result.access_token, result.user);
  return result;
}
