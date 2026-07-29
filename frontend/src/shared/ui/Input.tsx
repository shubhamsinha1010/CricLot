import { forwardRef, type InputHTMLAttributes } from "react";

export const Input = forwardRef<
  HTMLInputElement,
  InputHTMLAttributes<HTMLInputElement>
>(function Input({ className = "", ...props }, ref) {
  return (
    <input
      ref={ref}
      className={`w-full rounded-md border border-[var(--line)] bg-[var(--panel-deep)] px-3 py-2.5 text-[var(--cream)] outline-none transition placeholder:text-[var(--muted)] focus:border-[var(--accent)] ${className}`}
      {...props}
    />
  );
});
