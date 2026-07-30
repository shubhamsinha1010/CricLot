"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState, useTransition, type FormEvent } from "react";

import { resetPassword } from "@/features/auth/api";
import { ApiError } from "@/lib/api/client";
import { Button } from "@/shared/ui/Button";
import { Field } from "@/shared/ui/Field";
import { Input } from "@/shared/ui/Input";

export function ResetPasswordForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [token, setToken] = useState(searchParams.get("token") ?? "");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (password !== confirm) {
      setError("Passwords do not match");
      return;
    }
    setError(null);
    startTransition(async () => {
      try {
        await resetPassword(token.trim(), password);
        router.push("/");
        router.refresh();
      } catch (err) {
        setError(
          err instanceof ApiError ? err.message : "Could not reset password",
        );
      }
    });
  }

  return (
    <form onSubmit={onSubmit} className="mx-auto mt-8 max-w-md space-y-4">
      <Field label="Recovery code">
        <Input
          required
          minLength={10}
          value={token}
          onChange={(e) => setToken(e.target.value)}
          autoComplete="one-time-code"
          className="font-mono text-sm"
        />
      </Field>
      <Field label="New password">
        <Input
          required
          minLength={6}
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete="new-password"
        />
      </Field>
      <Field label="Confirm password">
        <Input
          required
          minLength={6}
          type="password"
          value={confirm}
          onChange={(e) => setConfirm(e.target.value)}
          autoComplete="new-password"
        />
      </Field>
      <Button type="submit" disabled={pending}>
        {pending ? "Please wait…" : "Update password & sign in"}
      </Button>
      {error && <p className="text-sm text-[var(--danger)]">{error}</p>}
      <p className="text-sm text-[var(--muted)]">
        Need a new code?{" "}
        <Link href="/forgot-password" className="text-[var(--accent)] underline">
          Request recovery
        </Link>
      </p>
    </form>
  );
}
