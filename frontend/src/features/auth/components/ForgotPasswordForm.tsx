"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, useTransition, type FormEvent } from "react";

import { forgotPassword } from "@/features/auth/api";
import { ApiError } from "@/lib/api/client";
import { Button } from "@/shared/ui/Button";
import { Field } from "@/shared/ui/Field";
import { Input } from "@/shared/ui/Input";

export function ForgotPasswordForm() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [resetToken, setResetToken] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [pending, startTransition] = useTransition();

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setMessage(null);
    setResetToken(null);
    setCopied(false);
    startTransition(async () => {
      try {
        const result = await forgotPassword(username);
        setMessage(result.message);
        if (result.reset_token) {
          setResetToken(result.reset_token);
        }
      } catch (err) {
        setError(
          err instanceof ApiError ? err.message : "Could not start recovery",
        );
      }
    });
  }

  async function copyToken() {
    if (!resetToken) return;
    try {
      await navigator.clipboard.writeText(resetToken);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="mx-auto mt-8 max-w-md space-y-4">
      <form onSubmit={onSubmit} className="space-y-4">
        <Field label="Username">
          <Input
            required
            minLength={3}
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            autoComplete="username"
          />
        </Field>
        <Button type="submit" disabled={pending}>
          {pending ? "Please wait…" : "Get recovery code"}
        </Button>
      </form>

      {error && <p className="text-sm text-[var(--danger)]">{error}</p>}
      {message && !resetToken && (
        <p className="text-sm text-[var(--muted)]">{message}</p>
      )}

      {resetToken && (
        <div className="space-y-3 rounded-2xl border border-[var(--accent)]/40 bg-[var(--accent)]/10 px-4 py-4">
          <p className="text-sm text-[var(--cream)]">{message}</p>
          <p className="break-all font-mono text-sm text-[var(--accent)]">
            {resetToken}
          </p>
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="secondary"
              className="!px-3 !py-2 text-xs"
              onClick={() => void copyToken()}
            >
              {copied ? "Copied" : "Copy code"}
            </Button>
            <Button
              type="button"
              className="!px-3 !py-2 text-xs"
              onClick={() =>
                router.push(
                  `/reset-password?token=${encodeURIComponent(resetToken)}`,
                )
              }
            >
              Set new password
            </Button>
          </div>
        </div>
      )}

      <p className="text-sm text-[var(--muted)]">
        Remembered it?{" "}
        <Link href="/login" className="text-[var(--accent)] underline">
          Log in
        </Link>
      </p>
    </div>
  );
}
