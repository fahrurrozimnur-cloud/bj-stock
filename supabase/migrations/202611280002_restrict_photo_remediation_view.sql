-- View diagnostik unit_photo_set_remediation (202608220001) berjalan sebagai
-- SECURITY DEFINER dan secara default bisa dibaca role anon lewat REST API.
-- View ini hanya untuk pemeriksaan internal; tutup untuk publik dan
-- batasi authenticated ke SELECT saja.
revoke all on public.unit_photo_set_remediation from anon;
revoke insert, update, delete, truncate, references, trigger
  on public.unit_photo_set_remediation from authenticated;
