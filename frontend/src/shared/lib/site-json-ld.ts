import { BRAND_LOGO_PATH, BRAND_NAME } from "@/shared/lib/brand";
import {
  DEFAULT_DESCRIPTION,
  getSiteUrl,
} from "@/shared/lib/seo";

/** Organization + WebApplication graph for the homepage. */
export function buildSiteJsonLd(): Record<string, unknown> {
  const siteUrl = getSiteUrl();
  const orgId = `${siteUrl}/#organization`;
  const appId = `${siteUrl}/#app`;

  return {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "Organization",
        "@id": orgId,
        name: BRAND_NAME,
        url: siteUrl,
        logo: `${siteUrl}${BRAND_LOGO_PATH}`,
        description: DEFAULT_DESCRIPTION,
      },
      {
        "@type": "WebApplication",
        "@id": appId,
        name: BRAND_NAME,
        url: siteUrl,
        applicationCategory: "SportsApplication",
        operatingSystem: "Web",
        description: DEFAULT_DESCRIPTION,
        publisher: { "@id": orgId },
        offers: {
          "@type": "Offer",
          price: "0",
          priceCurrency: "USD",
        },
        keywords:
          "auction website, cricket auction website, live cricket auction, online player auction",
      },
      {
        "@type": "WebSite",
        "@id": `${siteUrl}/#website`,
        url: siteUrl,
        name: BRAND_NAME,
        description: DEFAULT_DESCRIPTION,
        publisher: { "@id": orgId },
      },
    ],
  };
}
