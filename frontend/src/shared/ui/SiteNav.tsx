import { headers } from "next/headers";

import { BrandLogo } from "@/shared/ui/BrandLogo";
import { SiteNavAuth } from "@/shared/ui/SiteNavAuth";
import { SiteNavLinks } from "@/shared/ui/SiteNavLinks";

/** Server shell — auth/active links stay in tiny client leaves. */
export async function SiteNav() {
  const pathname = (await headers()).get("x-pathname") ?? "";
  if (/^\/auctions\/[^/]+\/display\/?$/.test(pathname)) {
    return null;
  }

  return (
    <header className="mb-8 border-b border-[var(--line)] pb-4">
      <nav
        className="flex flex-wrap items-center justify-between gap-3"
        aria-label="Main"
      >
        <div className="flex flex-wrap items-center gap-2 sm:gap-3">
          <BrandLogo size="nav" priority={pathname === "/" || pathname === ""} />
          <SiteNavLinks />
        </div>
        <SiteNavAuth />
      </nav>
    </header>
  );
}
