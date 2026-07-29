import { Suspense } from "react";

import { AuthPanel } from "@/features/auth/components/AuthPanel";

export default function LoginPage() {
  return (
    <main>
      <p className="text-xs uppercase tracking-[0.35em] text-[var(--accent)]">
        Account
      </p>
      <h1 className="mt-2 font-display text-5xl text-[var(--cream)]">Log in</h1>
      <p className="mt-2 text-[var(--muted)]">
        Sign in to create or join an auction room.
      </p>
      <Suspense fallback={<p className="mt-8 text-[var(--muted)]">Loading…</p>}>
        <AuthPanel mode="login" />
      </Suspense>
    </main>
  );
}
