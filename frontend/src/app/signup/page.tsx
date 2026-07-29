import { Suspense } from "react";

import { AuthPanel } from "@/features/auth/components/AuthPanel";

export default function SignupPage() {
  return (
    <main>
      <p className="text-xs uppercase tracking-[0.35em] text-[var(--accent)]">
        Account
      </p>
      <h1 className="mt-2 font-display text-5xl text-[var(--cream)]">Sign up</h1>
      <p className="mt-2 text-[var(--muted)]">
        Pick a username — you will use it across auction rooms.
      </p>
      <Suspense fallback={<p className="mt-8 text-[var(--muted)]">Loading…</p>}>
        <AuthPanel mode="signup" />
      </Suspense>
    </main>
  );
}
