"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";

import { useAuthUser } from "@/features/auth/components/AuthPanel";
import { BRAND_NAME } from "@/shared/lib/brand";

const LINKS = [
  { href: "/fixtures", label: "Fixtures" },
  { href: "/catalog", label: "Leagues" },
  { href: "/join", label: "Join" },
  { href: "/rooms", label: "My rooms", auth: true },
] as const;

function linkActive(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function SiteNav() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, ready, logout } = useAuthUser();
  const onAuthPage = pathname === "/login" || pathname === "/signup";

  return (
    <header className="mb-8 border-b border-[var(--line)] pb-4">
      <nav
        className="flex flex-wrap items-center justify-between gap-3"
        aria-label="Main"
      >
        <div className="flex flex-wrap items-center gap-1 sm:gap-2">
          <Link
            href="/"
            className={`rounded-md px-2 py-1.5 font-display text-xl tracking-wide transition ${
              pathname === "/"
                ? "text-[var(--accent)]"
                : "text-[var(--cream)] hover:text-[var(--accent)]"
            }`}
          >
            {BRAND_NAME}
          </Link>
          {LINKS.map((link) => {
            if ("auth" in link && link.auth && !user) return null;
            const active = linkActive(pathname, link.href);
            return (
              <Link
                key={link.href}
                href={link.href}
                className={`rounded-md px-3 py-1.5 text-sm font-semibold transition ${
                  active
                    ? "bg-[var(--accent)]/15 text-[var(--accent)]"
                    : "text-[var(--muted)] hover:bg-white/5 hover:text-[var(--cream)]"
                }`}
              >
                {link.label}
              </Link>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center gap-2 text-sm">
          {!ready ? (
            <span className="px-2 text-[var(--muted)]">…</span>
          ) : user ? (
            <>
              <span className="px-2 text-[var(--muted)]">@{user.username}</span>
              <button
                type="button"
                onClick={() => {
                  logout();
                  router.push("/");
                  router.refresh();
                }}
                className="rounded-md px-3 py-1.5 font-semibold text-[var(--muted)] transition hover:bg-white/5 hover:text-[var(--cream)]"
              >
                Log out
              </button>
            </>
          ) : onAuthPage ? null : (
            <>
              <Link
                href={`/login?next=${encodeURIComponent(pathname)}`}
                className="rounded-md px-3 py-1.5 font-semibold text-[var(--muted)] transition hover:bg-white/5 hover:text-[var(--cream)]"
              >
                Log in
              </Link>
              <Link
                href={`/signup?next=${encodeURIComponent(pathname)}`}
                className="rounded-md bg-[var(--accent)] px-3 py-1.5 font-semibold text-[var(--ink)] transition hover:brightness-110"
              >
                Sign up
              </Link>
            </>
          )}
        </div>
      </nav>
    </header>
  );
}
