import type { Metadata } from "next";
import { Libre_Franklin, Oswald } from "next/font/google";

import { SiteNav } from "@/shared/ui/SiteNav";
import { BRAND_NAME } from "@/shared/lib/brand";

import "./globals.css";

const body = Libre_Franklin({
  subsets: ["latin"],
  variable: "--font-body",
});

const display = Oswald({
  subsets: ["latin"],
  variable: "--font-display",
});

export const metadata: Metadata = {
  title: BRAND_NAME,
  description: "Live cricket player auctions for private leagues — CricLot",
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
