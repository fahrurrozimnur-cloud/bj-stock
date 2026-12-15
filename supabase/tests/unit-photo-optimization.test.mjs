import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const surfaces = [
  "../../app/(dashboard)/units/page.tsx",
  "../../app/(dashboard)/units/[id]/photo-gallery.tsx",
  "../../app/katalog/page.tsx",
  "../../app/katalog/[id_unit]/client.tsx",
];

// Components keep next/image + responsive sizes and never opt out per image, so the
// optimizer can be switched back on from one place (next.config.ts).
for (const surface of surfaces) {
  const source = await readFile(new URL(surface, import.meta.url), "utf8");
  assert.match(source, /next\/image/, `${surface} must use next/image`);
  assert.doesNotMatch(source, /\bunoptimized\b/, `${surface} must not opt out of optimization per image; use next.config.ts`);
  assert.match(source, /\bsizes=/, `${surface} must declare responsive image sizes`);
}

const configSource = await readFile(new URL("../../next.config.ts", import.meta.url), "utf8");
assert.match(configSource, /remotePatterns/);
assert.match(configSource, /new URL\(["']\/storage\/v1\/object\/public\/unit-photos\/\*\*["']/);
// Vercel Hobby image-optimization quota returns 402 OPTIMIZED_IMAGE_REQUEST_PAYMENT_REQUIRED,
// which broke every unit photo. Photos are served straight from public Supabase Storage.
assert.match(configSource, /unoptimized:\s*true/, "next.config.ts must disable Vercel Image Optimization (Hobby quota 402)");
assert.match(configSource, /OPTIMIZED_IMAGE_REQUEST_PAYMENT_REQUIRED/, "next.config.ts must document why the optimizer is disabled");

console.log("unit photo optimization source contracts passed");
