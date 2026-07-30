import { apiRequest, persistAuth, type AuthUser } from "@/lib/api/client";

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: AuthUser;
}

export interface ForgotPasswordResponse {
  message: string;
  reset_token?: string | null;
  expires_in_minutes?: number | null;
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

export async function forgotPassword(
  username: string,
): Promise<ForgotPasswordResponse> {
  return apiRequest<ForgotPasswordResponse>("/api/v1/auth/forgot-password", {
    body: { username },
    auth: false,
  });
}

export async function resetPassword(token: string, newPassword: string) {
  const result = await apiRequest<AuthResponse>("/api/v1/auth/reset-password", {
    body: { token, new_password: newPassword },
    auth: false,
  });
  persistAuth(result.access_token, result.user);
  return result;
}
