import { ForgotPasswordForm } from "@/features/auth/components/ForgotPasswordForm";

export default function ForgotPasswordPage() {
  return (
    <main>
      <p className="text-xs uppercase tracking-[0.35em] text-[var(--accent)]">
        Account
      </p>
      <h1 className="mt-2 font-display text-5xl text-[var(--cream)]">
        Recover account
      </h1>
      <p className="mt-2 max-w-xl text-[var(--muted)]">
        Enter your username to get a one-time recovery code. Copy it now — there
        is no email delivery in this MVP (same idea as host keys).
      </p>
      <ForgotPasswordForm />
    </main>
  );
}
