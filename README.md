# Real-Time Cuaca Negeri Melaka

Papan pemuka ramalan cuaca, amaran MET Malaysia dan aras air sungai JPS untuk Negeri Melaka.

- **index.html**: papan pemuka (dibuka melalui GitHub Pages).
- **scripts/kemaskini.py**: skrip Python yang mengambil data:
  - ramalan dan amaran cuaca daripada API data.gov.my (MET Malaysia), 14 lokasi Melaka;
  - aras air sungai stesen JPS Melaka (kini 25 stesen) daripada publicinfobanjir.water.gov.my;
  - hujan stesen JPS Melaka (kini 41 stesen): 1 jam terakhir, sejak tengah malam dan 6 hari lepas.
- Koordinat stesen diambil sendiri daripada senarai stesen JPS, jadi stesen baharu terus muncul di peta.
  **scripts/stesen_aras_air.json** hanya sandaran jika senarai JPS tidak dapat dibaca.
- **data/**: hasil skrip: `cuaca.json`, `aras_air.json/.csv/.xlsx`, `hujan.json/.csv/.xlsx`.
- **.github/workflows/kemaskini.yml**: GitHub Actions menjalankan skrip setiap 15 minit di pelayan GitHub (tiada CMD di komputer anda).

## Cara pasang (sekali sahaja)

1. Cipta repositori **Public** baharu di GitHub (contoh: `cuaca-melaka`).
2. Muat naik semua fail dan folder ini (termasuk folder `.github` dan `data`).
3. **Settings → Actions → General → Workflow permissions**: pilih **Read and write permissions** → Save.
4. **Settings → Pages**: Source **Deploy from a branch**, Branch **main** / **(root)** → Save.
5. **Actions → Kemaskini data cuaca, hujan & aras air → Run workflow** untuk ujian pertama.
6. Papan pemuka: `https://<nama-akaun>.github.io/<nama-repo>/`

## Nota

- Percuma untuk repositori Public (minit Actions tanpa had).
- Jadual GitHub boleh lewat 5–15 minit ketika sibuk. Jadual dihentikan oleh GitHub jika repositori tiada aktiviti 60 hari; commit data automatik biasanya mengekalkannya aktif.
- Jangan simpan kata laluan dalam kod. Jika mahu muat naik ke ArcGIS Enterprise kemudian, gunakan **Settings → Secrets and variables → Actions**.
- Fail Excel terkini: `https://<nama-akaun>.github.io/<nama-repo>/data/aras_air.xlsx` dan `.../data/hujan.xlsx`
