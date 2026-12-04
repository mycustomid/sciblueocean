# Yang masih contoh di situs tamu (bahan laporan ke klien)

Internal. Tidak ikut terbit (hanya `dist/` dan `php-server/` yang dibungkus).

| Bagian | Kondisi sekarang | Yang dibutuhkan dari klien |
|---|---|---|
| Foto unit long stay | Apartemen 2BR, 3BR, penthouse tampil tanpa foto; foto interior yang ada hanya unit 1BR (kiriman klien 2026-12-04, `assets/miague/`) | Foto tiap tipe; juga foto dapur "angle 2" bila ada (kiriman hanya angle 1 dan 3) |
| Tarif per tipe | Hanya unit 1BR yang bisa dipesan, tarif dari sistem | Harga dan kapasitas unit lain |
| Tipe kamar sampai ke staf | Belum. Form booking tidak mengirim tipe; staf menetapkan kamar saat konfirmasi | Keputusan alur: tamu memilih tipe atau staf yang menetapkan |
| Peta halaman pencarian | Skema Bonapriso, pin bukan lokasi asli. Halaman listing Miague sudah memakai pin Google asli | Alamat/koordinat Ebène dan Amara (`src/data/locations.ts`) |
| Ulasan Google | Miague: salinan 1 ulasan asli dari listing (dibaca 2026-12-04, `src/data/reviews-snapshot.ts`), tidak update otomatis | Kunci Google Places + Place ID di `sbo-private/config.php` supaya otomatis |
| Foto Ebène dan Amara | Rendu arsitektur | Foto asli setelah bangunan jadi |
| Indeks mesin pencari | Masih noindex | Persetujuan untuk dibuka |
