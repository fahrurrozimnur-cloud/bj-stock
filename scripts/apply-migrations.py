#!/usr/bin/env python3
"""Terapkan semua file supabase/migrations/*.sql ke project Supabase, berurutan.

Bagian dari PROJEK KATALOG WEBSITE OTOMATIS. Dipakai saat menyiapkan database
untuk toko baru (project Supabase kosong).

Pemakaian:
  SUPABASE_ACCESS_TOKEN=sbp_xxx python3 scripts/apply-migrations.py <project-ref>
  python3 scripts/apply-migrations.py <project-ref> --dry-run      # hanya tampilkan urutan

- Token = Personal Access Token Supabase (Account -> Access Tokens), BUKAN secret key project.
- Setiap file dijalankan dalam satu transaksi dan dicatat di
  supabase_migrations.schema_migrations; file yang sudah tercatat dilewati,
  jadi aman dijalankan ulang setelah gagal di tengah.
- Berhenti di file pertama yang gagal dan menampilkan pesan error Postgres.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIGRATIONS = ROOT / "supabase" / "migrations"


def query(ref: str, token: str, sql: str):
    request = urllib.request.Request(
        f"https://api.supabase.com/v1/projects/{ref}/database/query",
        data=json.dumps({"query": sql}).encode(),
        method="POST",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            return json.loads(response.read() or b"null")
    except urllib.error.HTTPError as error:
        body = error.read().decode(errors="replace")
        raise RuntimeError(f"HTTP {error.code}: {body[:800]}") from error


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry_run = "--dry-run" in sys.argv
    if len(args) != 1:
        print(__doc__)
        return 2
    ref = args[0]
    files = sorted(MIGRATIONS.glob("*.sql"))
    if dry_run:
        for path in files:
            print(path.name)
        print(f"{len(files)} migration")
        return 0

    # Proxy sesi Claude Code menyuntikkan token sendiri; di komputer biasa isi env-nya.
    token = os.environ.get("SUPABASE_ACCESS_TOKEN", "proxy-injected")
    applied = {
        row["version"]
        for row in query(ref, token, "select version from supabase_migrations.schema_migrations") or []
    }
    for path in files:
        version, name = path.stem.split("_", 1)
        if version in applied:
            print(f"SKIP {path.name} (sudah tercatat)")
            continue
        sql = path.read_text(encoding="utf-8")
        safe_name = name.replace("'", "''")
        wrapped = (
            "begin;\n" + sql + "\n;\n"
            f"insert into supabase_migrations.schema_migrations (version, name) values ('{version}', '{safe_name}');\n"
            "commit;\n"
        )
        try:
            query(ref, token, wrapped)
        except RuntimeError as error:
            print(f"GAGAL {path.name}: {error}")
            return 1
        print(f"OK   {path.name}")
    print("Selesai.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
