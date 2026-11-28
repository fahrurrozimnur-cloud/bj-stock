"use client";

import { FormEvent, useState } from "react";
import { createBrowserClient } from "@supabase/ssr";

export function LoginForm() {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const supabase = createBrowserClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
  );

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    setError("");

    const formData = new FormData(e.currentTarget);
    const email = formData.get("email") as string;
    const password = formData.get("password") as string;

    const { data, error } = await supabase.auth.signInWithPassword({ email, password });

    if (error) {
      setError(error.message);
      setBusy(false);
      return;
    }

    const role = data.user?.app_metadata?.role;
    if (role !== "admin" && role !== "teknisi" && role !== "owner") {
      await supabase.auth.signOut();
      setError("Akun tidak terdaftar sebagai admin, teknisi, atau owner.");
      setBusy(false);
      return;
    }

    window.location.href = "/units";
  }

  return (
    <form onSubmit={handleSubmit} className="mt-8 space-y-5">
      <label className="block">
        <span className="mb-2 block text-sm font-bold text-[var(--text-secondary)]">Email</span>
        <input
          className="w-full rounded-xl border border-[var(--border)] bg-[var(--surface)] px-4 py-3 outline-none transition focus:border-[var(--brand-primary)] focus:ring-2 focus:ring-[var(--brand-primary)]/20"
          name="email"
          type="email"
          autoComplete="email"
          required
        />
      </label>
      <label className="block">
        <span className="mb-2 block text-sm font-bold text-[var(--text-secondary)]">Password</span>
        <input
          className="w-full rounded-xl border border-[var(--border)] bg-[var(--surface)] px-4 py-3 outline-none transition focus:border-[var(--brand-primary)] focus:ring-2 focus:ring-[var(--brand-primary)]/20"
          name="password"
          type="password"
          autoComplete="current-password"
          minLength={8}
          required
        />
      </label>
      {error && (
        <p className="rounded-lg bg-red-950/40 px-3 py-2 text-sm text-red-400" role="alert">
          {error}
        </p>
      )}
      <button
        className="w-full rounded-xl bg-[var(--brand-primary)] px-4 py-3 font-bold text-white transition shadow-[0_0_18px_rgba(168,85,247,0.35)] hover:bg-[var(--brand-strong)] disabled:cursor-wait disabled:opacity-60"
        type="submit"
        disabled={busy}
      >
        {busy ? "Memeriksa..." : "Masuk"}
      </button>
    </form>
  );
}
