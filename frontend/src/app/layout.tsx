import type { Metadata } from "next";
import { Libre_Franklin, Oswald } from "next/font/google";

import { SiteNav } from "@/shared/ui/SiteNav";
import { BRAND_LOGO_PATH, BRAND_NAME } from "@/shared/lib/brand";
import {
  DEFAULT_DESCRIPTION,
  DEFAULT_TITLE,
  getSiteUrl,
  SEO_KEYWORDS,
  SITE_NAME,
} from "@/shared/lib/seo";

import "./globals.css";

const body = Libre_Franklin({
  subsets: ["latin"],
  variable: "--font-body",
});

const display = Oswald({
  subsets: ["latin"],
  variable: "--font-display",
});

const siteUrl = getSiteUrl();

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: {
    default: DEFAULT_TITLE,
    template: `%s | ${SITE_NAME}`,
  },
  description: DEFAULT_DESCRIPTION,
  applicationName: BRAND_NAME,
  keywords: [...SEO_KEYWORDS],
  authors: [{ name: BRAND_NAME }],
  creator: BRAND_NAME,
  category: "sports",
  alternates: {
    canonical: "/",
  },
  openGraph: {
    type: "website",
    locale: "en_US",
    url: siteUrl,
    siteName: SITE_NAME,
    title: DEFAULT_TITLE,
    description: DEFAULT_DESCRIPTION,
  },
  twitter: {
    card: "summary_large_image",
    title: DEFAULT_TITLE,
    description: DEFAULT_DESCRIPTION,
  },
  robots: {
    index: true,
    follow: true,
    googleBot: {
      index: true,
      follow: true,
      "max-image-preview": "large",
      "max-snippet": -1,
      "max-video-preview": -1,
    },
  },
  icons: {
    icon: [{ url: BRAND_LOGO_PATH, type: "image/jpeg" }],
    apple: [{ url: BRAND_LOGO_PATH }],
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className={`${body.variable} ${display.variable} antialiased`}>
        <div className="mx-auto min-h-screen w-full max-w-7xl px-4 py-6 md:px-8 md:py-10">
          <SiteNav />
          {children}
        </div>
      </body>
    </html>
  );
}
