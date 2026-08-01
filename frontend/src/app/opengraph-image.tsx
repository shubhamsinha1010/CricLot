import { ImageResponse } from "next/og";

import { BRAND_NAME } from "@/shared/lib/brand";

export const alt = `${BRAND_NAME} — live cricket auction website`;
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          padding: "64px 72px",
          background:
            "linear-gradient(165deg, #152e22 0%, #0a1a12 45%, #08140e 100%)",
          color: "#f3efe4",
          fontFamily: "system-ui, sans-serif",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 16,
            fontSize: 28,
            letterSpacing: "0.28em",
            textTransform: "uppercase",
            color: "#f2c94c",
          }}
        >
          Live auction website
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
          <div
            style={{
              display: "flex",
              fontSize: 108,
              fontWeight: 700,
              letterSpacing: "0.04em",
              lineHeight: 1,
            }}
          >
            {BRAND_NAME}
          </div>
          <div
            style={{
              display: "flex",
              maxWidth: 900,
              fontSize: 36,
              lineHeight: 1.35,
              color: "#9bb39f",
            }}
          >
            Host IPL-style cricket auctions online — share a code, bid live,
            fill squads.
          </div>
        </div>

        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            fontSize: 24,
            color: "#9bb39f",
          }}
        >
          <span>Friends · leagues · local tournaments</span>
          <span style={{ color: "#f2c94c" }}>Bid. Sold. Next.</span>
        </div>
      </div>
    ),
    { ...size },
  );
}
