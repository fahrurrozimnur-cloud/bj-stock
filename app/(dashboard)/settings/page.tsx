import Link from "next/link";

export default function SettingsPage() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-6 sm:px-6">
      <h1 className="text-2xl font-black text-[var(--text-primary)]">Pengaturan</h1>
      <div className="mt-6 grid gap-4">
        <Link className="block rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6 hover:border-[var(--brand-primary)] hover:shadow-md" href="/settings/accounts">
          <h2 className="text-lg font-black">Manajemen Akun</h2>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">Buat, nonaktifkan, atau aktifkan kembali akun Admin dan Teknisi.</p>
        </Link>
        <Link className="block rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6 hover:border-[var(--brand-primary)] hover:shadow-md" href="/settings/app-settings">
          <h2 className="text-lg font-black">Pengaturan Aplikasi</h2>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">Ubah durasi garansi default dan ambang alert stok lama.</p>
        </Link>
      </div>
    </main>
  );
}
