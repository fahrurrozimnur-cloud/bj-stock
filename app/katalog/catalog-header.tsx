import type { ReactNode } from "react";

export type CatalogContactLinks = {
  readonly whatsappNumber: string;
  readonly instagramUrl: string;
  readonly tiktokUrl: string;
  readonly mapsUrl: string;
};

type HeaderLink = {
  readonly key: string;
  readonly label: string;
  readonly ariaLabel: string;
  readonly href: string;
  readonly icon: ReactNode;
};

const iconProps = {
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 2,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
  className: "h-5 w-5 shrink-0 md:h-4 md:w-4",
  "aria-hidden": true,
};

function buildLinks({ whatsappNumber, instagramUrl, tiktokUrl, mapsUrl }: CatalogContactLinks): HeaderLink[] {
  const links: HeaderLink[] = [];
  const waDigits = whatsappNumber.replace(/\D/g, "");
  if (waDigits) {
    links.push({
      key: "whatsapp",
      label: "WhatsApp",
      ariaLabel: "Chat WhatsApp Optimus Computindo",
      href: `https://wa.me/${waDigits}`,
      icon: (
        <svg {...iconProps}>
          <path d="M3 21l1.7-4.6A8.5 8.5 0 1 1 8 19.6Z" />
          <path d="M9 9.5c0 3 2.5 5.5 5.5 5.5l1-1.5-2-1-1 .8a4 4 0 0 1-1.8-1.8l.8-1-1-2Z" />
        </svg>
      ),
    });
  }
  if (instagramUrl) {
    links.push({
      key: "instagram",
      label: "Instagram",
      ariaLabel: "Instagram Optimus Computindo",
      href: instagramUrl,
      icon: (
        <svg {...iconProps}>
          <rect x="3" y="3" width="18" height="18" rx="5" />
          <circle cx="12" cy="12" r="4" />
          <path d="M17.5 6.5h.01" />
        </svg>
      ),
    });
  }
  if (tiktokUrl) {
    links.push({
      key: "tiktok",
      label: "TikTok",
      ariaLabel: "TikTok Optimus Computindo",
      href: tiktokUrl,
      icon: (
        <svg {...iconProps}>
          <path d="M9 12a4 4 0 1 0 4 4V3a5 5 0 0 0 5 5" />
        </svg>
      ),
    });
  }
  if (mapsUrl) {
    links.push({
      key: "maps",
      label: "Maps",
      ariaLabel: "Lokasi Optimus Computindo di Google Maps",
      href: mapsUrl,
      icon: (
        <svg {...iconProps}>
          <path d="M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0Z" />
          <circle cx="12" cy="10" r="2.5" />
        </svg>
      ),
    });
  }
  return links;
}

export function CatalogHeader({ links: contacts }: { readonly links: CatalogContactLinks }) {
  const links = buildLinks(contacts);

  return (
    <header className="z-10 bg-[#9f1a21] bg-[url('/katalog-header.webp')] bg-cover bg-left-top md:sticky md:bg-top md:top-0">
      <div className="mx-auto flex max-w-6xl flex-col gap-3 px-5 py-4 md:flex-row md:items-center md:gap-6 md:px-6 md:py-3">
        <div className="flex min-w-0 items-center gap-4">
          <img src="/logo.png" alt="Optimus Computindo" width={56} height={56} className="h-14 w-14 shrink-0 md:h-11 md:w-11" />
          <div className="min-w-0 [text-shadow:0_1px_2px_rgb(0_0_0/0.35)]">
            <h1 className="text-lg font-bold text-white">Optimus Computindo</h1>
            <p className="mt-0.5 text-[12px] text-white/85">Katalog lengkap dan update.</p>
          </div>
        </div>

        {links.length > 0 && (
          <nav aria-label="Kontak dan media sosial Optimus Computindo" className="flex gap-2 md:ml-auto">
            {links.map((link) => (
              <a
                key={link.key}
                href={link.href}
                target="_blank"
                rel="noopener noreferrer"
                aria-label={link.ariaLabel}
                className="flex min-h-12 min-w-0 flex-1 flex-col items-center justify-center gap-1 rounded-xl border border-white/25 bg-black/25 px-1 py-1.5 text-[11px] font-bold text-white transition-colors hover:bg-black/40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white md:min-h-10 md:flex-none md:flex-row md:gap-2 md:px-3.5 md:py-2 md:text-sm"
              >
                {link.icon}
                <span className="truncate">{link.label}</span>
              </a>
            ))}
          </nav>
        )}
      </div>
    </header>
  );
}
