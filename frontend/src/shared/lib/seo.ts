import { BRAND_NAME } from "@/shared/lib/brand";

/** Canonical public origin — set `NEXT_PUBLIC_SITE_URL` in production. */
export function getSiteUrl(): string {
  const fromEnv = process.env.NEXT_PUBLIC_SITE_URL?.replace(/\/$/, "");
  if (fromEnv) return fromEnv;
  if (process.env.VERCEL_URL) return `https://${process.env.VERCEL_URL}`;
  return "http://localhost:3000";
}

export const SITE_NAME = BRAND_NAME;

/** Primary search phrasing we optimize public pages for. */
export const SEO_KEYWORDS = [
  "auction website",
  "cricket auction website",
  "live cricket auction",
  "online player auction",
  "IPL style auction",
  "auction for friends",
  "live bidding website",
  "cricket player auction online",
  "CricLot",
] as const;

export const DEFAULT_TITLE =
  "CricLot | Live Cricket Auction Website for Friends & Leagues";

export const DEFAULT_DESCRIPTION =
  "CricLot is a live cricket auction website — host IPL-style player auctions online, share a room code, bid in real time, and fill squads with friends.";

/** Public marketing routes included in the sitemap. */
export const SITEMAP_PATHS = [
  "/",
  "/catalog",
  "/join",
  "/create/custom",
  "/fixtures",
  "/how-to",
  "/points",
] as const;
