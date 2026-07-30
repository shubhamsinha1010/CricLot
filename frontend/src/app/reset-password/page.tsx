import { Suspense } from "react";

import { ResetPasswordForm } from "@/features/auth/components/ResetPasswordForm";

export default function ResetPasswordPage() {
  return (
    <main>
      <p className="text-xs uppercase tracking-[0.35em] text-[var(--accent)]">
        Account
      </p>
      <h1 className="mt-2 font-display text-5xl text-[var(--cream)]">
        Set new password
      </h1>
      <p className="mt-2 text-[var(--muted)]">
        Paste your recovery code and choose a new password. You will be signed
        in afterward.
      </p>
      <Suspense fallback={<p className="mt-8 text-[var(--muted)]">Loading…</p>}>
        <ResetPasswordForm />
      </Suspense>
    </main>
  );
}
