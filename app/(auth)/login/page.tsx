import Image from "next/image";
import logo from "@/assets/logo.png";
import { LoginForm } from "./login-form";

export default function LoginPage() {
  return (
    <main className="grid min-h-screen bg-[var(--ink)] lg:grid-cols-[1.2fr_1fr]">
      <section className="hidden border-r border-white/10 p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <div className="flex items-center gap-4">
          <Image className="size-16" src={logo} alt="" priority />
          <p className="text-sm font-bold uppercase tracking-[0.3em] text-[var(--brand-accent)]">Optimus Computindo</p>
        </div>
        <div>
          <p className="max-w-xl text-5xl font-black leading-[1.05]">
            Satu tempat untuk unit, part, dan pekerjaan servis.
          </p>
          <p className="mt-6 text-[var(--text-muted)]">Yogyakarta</p>
        </div>
      </section>
      <section className="grid place-items-center bg-[var(--surface-2)] p-6 sm:p-12">
        <div className="w-full max-w-md">
          <div className="flex items-center gap-3 lg:hidden">
            <Image className="size-14" src={logo} alt="Optimus Computindo" priority />
            <p className="text-sm font-bold uppercase tracking-[0.25em] text-[var(--brand-text)]">Optimus Computindo</p>
          </div>
          <h1 className="mt-3 text-4xl font-black tracking-tight">Masuk ke Optimus Stock</h1>
          <p className="mt-3 text-[var(--text-secondary)]">Gunakan akun admin, teknisi, atau owner.</p>
          <LoginForm />
        </div>
      </section>
    </main>
  );
}
