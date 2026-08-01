import Image from "next/image";
import Link from "next/link";

import { BRAND_LOGO_PATH, BRAND_NAME } from "@/shared/lib/brand";

type BrandLogoProps = {
  /** Visual size for the mark */
  size?: "nav" | "hero";
  /** Wrap in a home link (default true) */
  href?: string | null;
  className?: string;
  priority?: boolean;
};

const SIZES = {
  nav: { width: 148, height: 118, className: "h-10 w-auto sm:h-11" },
  hero: {
    width: 420,
    height: 336,
    className: "h-auto w-full max-w-[18rem] sm:max-w-[22rem] md:max-w-[26rem]",
  },
} as const;

export function BrandLogo({
  size = "nav",
  href = "/",
  className = "",
  priority = false,
}: BrandLogoProps) {
  const dims = SIZES[size];
  const image = (
    <Image
      src={BRAND_LOGO_PATH}
      alt={BRAND_NAME}
      width={dims.width}
      height={dims.height}
      priority={priority}
      className={`${dims.className} rounded-lg object-contain shadow-[0_8px_28px_rgba(0,0,0,0.28)] ${className}`}
    />
  );

  if (!href) return image;

  return (
    <Link
      href={href}
      className="inline-flex shrink-0 transition hover:brightness-110 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--accent)]"
      aria-label={`${BRAND_NAME} home`}
    >
      {image}
    </Link>
  );
}
