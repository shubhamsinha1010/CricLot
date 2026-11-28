"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const PUBLIC_LINKS = [
  { href: "/fixtures", label: "Fixtures" },
  { href: "/catalog", label: "Leagues" },
  { href: "/how-to", label: "How to" },
  { href: "/points", label: "Points" },
  { href: "/join", label: "Join" },
] as const;

function linkActive(pathname: string, href: string): boolean {
  return pathname === href || pathname.startsWith(`${href}/`);
}

/** Active-state nav links — small client leaf. */
export function SiteNavLinks() {
  const pathname = usePathname();

  return (
    <>
      {PUBLIC_LINKS.map((link) => {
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
    </>
  );
}
