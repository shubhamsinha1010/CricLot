"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, useTransition, type FormEvent } from "react";

import { login, signup } from "@/features/auth/api";
import {
  AUTH_CHANGE_EVENT,
  clearAuth,
  getStoredUser,
  type AuthUser,
  ApiError,
  apiRequest,
  getStoredToken,
} from "@/lib/api/client";
import { Button } from "@/shared/ui/Button";
import { Field } from "@/shared/ui/Field";
import { Input } from "@/shared/ui/Input";

function safeNextPath(raw: string | null): string {
  if (!raw || !raw.startsWith("/") || raw.startsWith("//")) return "/";
  return raw;
}

export function AuthPanel({ mode }: { mode: "login" | "signup" }) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const nextPath = safeNextPath(searchParams.get("next"));
  const { user, ready } = useAuthUser();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  useEffect(() => {
    if (!ready || !user) return;
    router.replace(nextPath === "/login" || nextPath === "/signup" ? "/" : nextPath);
  }, [ready, user, nextPath, router]);

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    startTransition(async () => {
      try {
        if (mode === "signup") {
          await signup(username, password);
        } else {
          await login(username, password);
        }
        router.push(nextPath === "/login" || nextPath === "/signup" ? "/" : nextPath);
        router.refresh();
      } catch (err) {
        if (err instanceof ApiError) {
          setError(err.message);
        } else if (err instanceof TypeError) {
          setError(
            "Cannot reach the server. Use the shared tunnel or :8080 link (not localhost on your phone).",
          );
        } else {
          setError("Auth failed");
        }
      }
    });
  }

  const otherHref =
    mode === "signup"
      ? `/login?next=${encodeURIComponent(nextPath)}`
      : `/signup?next=${encodeURIComponent(nextPath)}`;

  if (!ready || user) {
    return <p className="mt-8 text-[var(--muted)]">Already signed in — redirecting…</p>;
  }

  return (
    <form onSubmit={onSubmit} className="mx-auto mt-8 max-w-md space-y-4">
      <Field label="Username">
        <Input
          required
          minLength={3}
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          autoComplete="username"
        />
      </Field>
      {mode === "signup" && (
        <p className="text-xs text-[var(--muted)]">
          3 to 40 letters, numbers or underscores. No spaces.
        </p>
      )}
      <Field label="Password">
        <Input
          required
          minLength={6}
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete={mode === "signup" ? "new-password" : "current-password"}
        />
      </Field>
      <Button type="submit" disabled={pending}>
        {pending ? "Please wait…" : mode === "signup" ? "Create account" : "Log in"}
      </Button>
      {error && <p className="text-sm text-[var(--danger)]">{error}</p>}
      <div className="text-sm text-[var(--muted)]">
        {mode === "signup" ? (
          <p>
            Already have an account?{" "}
            <Link href={otherHref} className="text-[var(--accent)] underline">
              Log in
            </Link>
          </p>
        ) : (
          <>
            <p>
              New here?{" "}
              <Link href={otherHref} className="text-[var(--accent)] underline">
                Sign up
              </Link>
            </p>
            <p className="mt-2">
              Forgot password?{" "}
              <Link
                href="/forgot-password"
                className="text-[var(--accent)] underline"
              >
                Recover account
              </Link>
            </p>
          </>
        )}
      </div>
    </form>
  );
}

export function useAuthUser() {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const sync = () => {
      setUser(getStoredUser());
      setReady(true);
    };
    sync();
    window.addEventListener(AUTH_CHANGE_EVENT, sync);
    // Check the saved login still works; apiRequest clears it if not.
    if (getStoredToken()) apiRequest("/api/v1/auth/me").catch(() => {});
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener(AUTH_CHANGE_EVENT, sync);
      window.removeEventListener("storage", sync);
    };
  }, []);

  return {
    user,
    ready,
    logout() {
      clearAuth();
    },
  };
}
