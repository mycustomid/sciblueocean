# Yang masih contoh di situs tamu (bahan laporan ke klien)

Internal. Tidak ikut terbit (hanya `dist/` dan `php-server/` yang dibungkus).

| Bagian | Kondisi sekarang | Yang dibutuhkan dari klien |
|---|---|---|
| Foto interior kamar | 9 foto stok (Pexels), lihat `docs/ROOM-PHOTO-SOURCES.txt` | Foto asli tiap tipe kamar Miague |
| Tipe kamar (Classic, Confort, Suite) | Nama, luas, kapasitas, tempat tidur, fasilitas adalah contoh (`src/data/listings.ts`, `categories`) | Daftar tipe kamar yang benar, luas, fasilitas |
| Tarif per tipe | Satu tarif dari sistem untuk semua tipe | Tarif tiap tipe, lalu field tipe kamar di API booking |
| Tipe kamar sampai ke staf | Belum. Form booking tidak mengirim tipe; staf menetapkan kamar saat konfirmasi | Keputusan alur: tamu memilih tipe atau staf yang menetapkan |
| Peta halaman pencarian | Skema Bonapriso, pin bukan lokasi asli | Alamat/koordinat tiap residence (`src/data/locations.ts`) |
| Ulasan Google | Tersembunyi sampai kunci Google dan Place ID diisi di `sbo-private/config.php` | Place ID tiap residence dan kunci Google Places |
| Foto Ebène dan Amara | Rendu arsitektur | Foto asli setelah bangunan jadi |
| Indeks mesin pencari | Masih noindex | Persetujuan untuk dibuka |
