"use client";

import { useCallback, useEffect, useRef, useState } from "react";

type Slide = {
  readonly file: string;
  readonly caption: string;
  /** object-position for the cropped (mobile) view; ignored when fit is "contain". */
  readonly focus?: string;
  /** "contain" keeps the whole image visible (e.g. a poster with text). */
  readonly fit?: "cover" | "contain";
};

const SLIDES: readonly Slide[] = [
  { file: "slide-01", caption: "Stok laptop second lengkap & siap pakai", focus: "50% 45%" },
  { file: "slide-02", caption: "Kunjungi toko kami di Rembug Building", focus: "50% 40%" },
  { file: "slide-03", caption: "Jl. Veteran No. 148, Yogyakarta", focus: "50% 52%" },
  { file: "slide-04", caption: "Cek & coba langsung unitnya di toko", focus: "50% 45%" },
  { file: "slide-05", caption: "Pilihan harga mulai 1 jutaan", focus: "50% 40%" },
  { file: "slide-06", caption: "Pelanggan puas bawa pulang ThinkPad", focus: "50% 45%" },
  { file: "slide-07", caption: "Transaksi cepat, pelanggan senang", focus: "50% 35%" },
  { file: "slide-08", caption: "Belum diupload, langsung laku", fit: "contain" },
  { file: "slide-09", caption: "Servis beres, pelanggan tersenyum", focus: "50% 45%" },
  { file: "slide-10", caption: "Laptop baru, semangat baru", focus: "50% 45%" },
];

const INTERVAL_MS = 5000;
const RESUME_AFTER_MS = 8000;

export function CatalogHeroSlider() {
  const trackRef = useRef<HTMLDivElement>(null);
  const [active, setActive] = useState(0);
  const pausedUntil = useRef(0);

  const goTo = useCallback((index: number) => {
    const track = trackRef.current;
    if (!track) return;
    const next = (index + SLIDES.length) % SLIDES.length;
    track.scrollTo({ left: next * track.clientWidth, behavior: "smooth" });
  }, []);

  const pause = useCallback(() => {
    pausedUntil.current = Date.now() + RESUME_AFTER_MS;
  }, []);

  // Track which slide is visible (covers swipe, dots, and autoplay).
  useEffect(() => {
    const track = trackRef.current;
    if (!track) return;
    const onScroll = () => {
      const index = Math.round(track.scrollLeft / Math.max(1, track.clientWidth));
      setActive(Math.min(SLIDES.length - 1, Math.max(0, index)));
    };
    track.addEventListener("scroll", onScroll, { passive: true });
    return () => track.removeEventListener("scroll", onScroll);
  }, []);

  // Autoplay; respects reduced motion, hidden tabs, and recent user interaction.
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const timer = window.setInterval(() => {
      if (document.hidden || Date.now() < pausedUntil.current) return;
      const track = trackRef.current;
      if (!track) return;
      const current = Math.round(track.scrollLeft / Math.max(1, track.clientWidth));
      goTo(current + 1);
    }, INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [goTo]);

  return (
    <section aria-roledescription="carousel" aria-label="Galeri Optimus Computindo" className="px-5 pt-4 md:px-6 md:pt-5">
      <div className="relative overflow-hidden rounded-2xl border border-[var(--border)] bg-[var(--surface-2)]">
        <div
          ref={trackRef}
          className="flex snap-x snap-mandatory overflow-x-auto overscroll-x-contain [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
          onPointerDown={pause}
          onTouchStart={pause}
          onWheel={pause}
        >
          {SLIDES.map((slide, index) => {
            const src = `/slider/${slide.file}.webp`;
            const contain = slide.fit === "contain";
            return (
              <figure
                key={slide.file}
                className="relative m-0 aspect-[4/3] w-full shrink-0 snap-center overflow-hidden md:aspect-auto md:h-[380px]"
                aria-roledescription="slide"
                aria-label={`${index + 1} dari ${SLIDES.length}: ${slide.caption}`}
              >
                {/* Blurred fill behind "contain" images (all slides on desktop). */}
                <img
                  src={`/slider/${slide.file}-blur.webp`}
                  alt=""
                  aria-hidden="true"
                  className={`absolute inset-0 h-full w-full scale-110 object-cover blur-xl ${contain ? "" : "hidden md:block"}`}
                />
                <img
                  src={src}
                  alt={slide.caption}
                  loading={index === 0 ? "eager" : "lazy"}
                  fetchPriority={index === 0 ? "high" : "auto"}
                  decoding="async"
                  style={{ objectPosition: slide.focus ?? "50% 50%" }}
                  className={`relative h-full w-full ${contain ? "object-contain" : "object-cover md:object-contain"}`}
                />
                <figcaption className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/80 via-black/40 to-transparent px-4 pb-7 pt-10 text-[15px] font-bold leading-snug text-white md:px-6 md:pb-8 md:text-xl">
                  {slide.caption}
                </figcaption>
              </figure>
            );
          })}
        </div>

        <div className="pointer-events-none absolute inset-x-0 bottom-2 flex justify-center">
          <div className="pointer-events-auto flex gap-0.5">
            {SLIDES.map((slide, index) => (
              <button
                key={slide.file}
                type="button"
                aria-label={`Tampilkan slide ${index + 1}`}
                aria-current={index === active}
                onClick={() => { pause(); goTo(index); }}
                className="flex h-6 w-5 items-center justify-center"
              >
                <span className={`block h-1.5 rounded-full transition-all ${index === active ? "w-4 bg-white" : "w-1.5 bg-white/55"}`} />
              </button>
            ))}
          </div>
        </div>

        <button
          type="button"
          aria-label="Slide sebelumnya"
          onClick={() => { pause(); goTo(active - 1); }}
          className="absolute left-3 top-1/2 hidden size-10 -translate-y-1/2 items-center justify-center rounded-full bg-black/45 text-white hover:bg-black/65 md:flex"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" className="size-5" aria-hidden="true"><path d="m15 18-6-6 6-6" /></svg>
        </button>
        <button
          type="button"
          aria-label="Slide berikutnya"
          onClick={() => { pause(); goTo(active + 1); }}
          className="absolute right-3 top-1/2 hidden size-10 -translate-y-1/2 items-center justify-center rounded-full bg-black/45 text-white hover:bg-black/65 md:flex"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" className="size-5" aria-hidden="true"><path d="m9 18 6-6-6-6" /></svg>
        </button>
      </div>
    </section>
  );
}
