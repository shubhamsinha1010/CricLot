import photos from "@/features/auction/lib/bblPhotos.json";

/** BBL headshot from Wikimedia Commons; renders nothing when we have none. */
export function PlayerPhoto({
  name,
  theme,
  className = "h-20 w-20 md:h-28 md:w-28",
}: {
  name: string;
  theme?: string | null;
  className?: string;
}) {
  const src = (photos as Record<string, string>)[name];
  if (theme !== "bbl" || !src) return null;
  // CC licences require credit: link to the file page, which lists author and licence.
  const parts = src.split("/");
  const file = parts[parts.includes("thumb") && src.includes("px-") ? parts.length - 2 : parts.length - 1];
  return (
    <a
      href={`https://commons.wikimedia.org/wiki/File:${file}`}
      target="_blank"
      rel="noreferrer"
      title="Photo: Wikimedia Commons"
      className="shrink-0"
    >
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={src}
        alt={name}
        className={`${className} rounded-xl border border-[var(--line)] object-cover object-top`}
      />
    </a>
  );
}
