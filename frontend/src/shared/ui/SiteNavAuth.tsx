"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";

import { useAuthUser } from "@/features/auth/components/AuthPanel";

/** Auth chip + My rooms — only interactive nav JS that needs localStorage. */
export function SiteNavAuth() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, ready, logout } = useAuthUser();
  const onAuthPage = pathname === "/login" || pathname === "/signup";
  const roomsActive =
    pathname === "/rooms" || pathname.startsWith("/rooms/");

  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      {user ? (
        <Link
          href="/rooms"
          className={`rounded-md px-3 py-1.5 text-sm font-semibold transition ${
            roomsActive
              ? "bg-[var(--accent)]/15 text-[var(--accent)]"
              : "text-[var(--muted)] hover:bg-white/5 hover:text-[var(--cream)]"
          }`}
        >
          My rooms
        </Link>
      ) : null}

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
  );
}
