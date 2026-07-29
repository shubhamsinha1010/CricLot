import { forwardRef, type ButtonHTMLAttributes } from "react";

type Variant = "primary" | "secondary" | "danger" | "ghost";

const styles: Record<Variant, string> = {
  primary:
    "bg-[var(--accent)] text-[var(--ink)] hover:brightness-110 disabled:opacity-50",
  secondary:
    "bg-[var(--panel)] text-[var(--cream)] border border-[var(--line)] hover:border-[var(--accent)] disabled:opacity-50",
  danger:
    "bg-[var(--danger)] text-white hover:brightness-110 disabled:opacity-50",
  ghost:
    "bg-transparent text-[var(--cream)] hover:bg-white/5 disabled:opacity-50",
};

export const Button = forwardRef<
  HTMLButtonElement,
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }
>(function Button({ className = "", variant = "primary", ...props }, ref) {
  return (
    <button
      ref={ref}
      className={`inline-flex items-center justify-center gap-2 rounded-md px-4 py-2.5 text-sm font-semibold tracking-wide transition ${styles[variant]} ${className}`}
      {...props}
    />
  );
});
