export type AppRole = "admin" | "teknisi" | "owner";

export type NavItem = {
  href: string;
  label: string;
  icon: "scan" | "unit" | "stock" | "sales" | "warranty" | "service" | "customer" | "finance" | "dashboard" | "report" | "export" | "help" | "settings";
  roles: AppRole[];
  mobile: boolean;
};

// Fase katalog: hanya modul stok unit & pengaturan yang aktif.
// Modul penjualan, servis, garansi, keuangan, dll. menyusul (lihat supabase/migrations-bj-archive).
export const navItems: NavItem[] = [
  { href: "/units", label: "Unit", icon: "unit", roles: ["admin", "teknisi", "owner"], mobile: true },
  { href: "/katalog", label: "Katalog", icon: "export", roles: ["admin", "teknisi", "owner"], mobile: true },
  { href: "/settings", label: "Pengaturan", icon: "settings", roles: ["owner"], mobile: true },
];

export const itemsForRole = (role: AppRole) => navItems.filter((item) => item.roles.includes(role));
