"use client";

import { useEffect, type ReactNode } from "react";

/**
 * Full-bleed league skin (HD stadium backgrounds + palette).
 * Sets data-league-theme on <html> so CSS variables apply globally for the session.
 */
export function LeagueTheme({
  theme,
  children,
}: {
  theme?: string | null;
  children: ReactNode;
}) {
  const active = theme === "bbl" ? "bbl" : null;

  useEffect(() => {
    if (!active) return;
    const root = document.documentElement;
    root.dataset.leagueTheme = active;
    return () => {
      if (root.dataset.leagueTheme === active) {
        delete root.dataset.leagueTheme;
      }
    };
  }, [active]);

  return (
    <>
      {active === "bbl" && (
        <div className="league-theme-bbl" aria-hidden="true">
          <div className="league-theme-bbl__photo league-theme-bbl__photo--stadium" />
          <div className="league-theme-bbl__photo league-theme-bbl__photo--pitch" />
          <div className="league-theme-bbl__veil" />
        </div>
      )}
      <div className="relative z-10">{children}</div>
    </>
  );
}
