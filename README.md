# Robot Trading Simulasi HRedu (Paper Trading)

Robot **simulasi** untuk belajar strategi *averaging* (membeli lagi saat harga turun) pada kripto spot,
memakai **harga asli Indodax** tetapi **saldo bohongan**. Dibuat untuk bahan mengajar LKP HRedu Global Mandiri.

> ⚠️ **SIMULASI SAJA.** Tidak ada order sungguhan dan **tidak ada fitur penarikan (withdraw)**. Robot tidak menjamin untung.
> - Mode Indodax (backtest, paper trading, dashboard): **tanpa API key**; transaksi hanya angka di komputer Anda.
> - Mode **Binance Spot Testnet** (bab 9): memakai API key **khusus Testnet** (gratis, uang simulasi milik Binance).
>   Alamat server dikunci ke `https://testnet.binance.vision`; **jangan pernah** memasukkan API key Binance asli.

---------------------------------------------------------------------

## 1. Isi folder

| File / folder | Fungsi |
|---|---|
| `config.ini` | **Pengaturan** (saldo, step, take profit, stop loss, fee). Edit dengan Notepad. |
| `1_INSTAL.bat` | Instal pustaka (cukup sekali). |
| `2_BACKTEST.bat` | Mode 1: uji pada data harga masa lalu → ringkasan + grafik PNG. |
| `3_PAPER_TRADING.bat` | Mode 2: paper trading dengan harga live Indodax → log CSV. |
| `4_DASHBOARD.bat` | Tampilan dashboard di browser untuk peragaan di kelas. |
| `5_BINANCE_TESTNET.bat` | Mode Binance Spot Testnet (uang simulasi Binance). Lihat bab 9. |
| `.env.example` | Contoh file rahasia untuk key Testnet (salin menjadi `.env`). |
| `robot/` | Kode program (semua komentar Bahasa Indonesia). |
| `tes/` | Uji otomatis logika & skrip skenario untuk kelas. |
| `hasil/` | Keluaran: grafik PNG, log transaksi CSV, ringkasan. |
| `data/` | Data harga yang diunduh (disimpan agar tidak unduh ulang). |
| `panduan/` | Panduan Mengajar (DOCX + PDF) dan gambar contoh. |

## 2. Instal di Windows 10 (sekali saja)

1. **Pasang Python 3** dari <https://www.python.org/downloads/> (versi 3.10 atau lebih baru).
   Saat instal, **centang “Add python.exe to PATH”**.
2. Ekstrak `robot-trading-hredu.zip` ke folder, misalnya `C:\robot-trading-hredu`.
3. Klik dua kali **`1_INSTAL.bat`** (butuh internet; tunggu sampai ada tulisan “Selesai”).

Cara manual (tanpa .bat): buka PowerShell di folder tersebut, lalu
`py -3 -m pip install -r requirements.txt`.

Spesifikasi PC: i3 / RAM 8 GB sudah cukup. Instalasi ±300 MB.

## 3. Cara menjalankan

### Mode 1 — Backtest (uji pada data masa lalu)
Klik **`2_BACKTEST.bat`** (atau `python jalankan_backtest.py`).
Robot mengunduh candle Indodax (default 12 bulan, candle 1 jam), menjalankan strategi, lalu menampilkan:
untung/rugi, jumlah transaksi, **drawdown maksimum**, jumlah siklus, dan menyimpan **grafik PNG** (titik beli ▲,
jual take profit ▼, jual stop loss ✖) serta log transaksi di folder `hasil/`.

Contoh opsi: `python jalankan_backtest.py --pasangan ethidr --hari 180 --step 2.5 --sl 10`

### Mode 2 — Paper trading (harga live)
Klik **`3_PAPER_TRADING.bat`** (atau `python jalankan_paper.py`). Robot cek harga live tiap 30 detik (ubah di
`config.ini`), mengeksekusi beli/jual **simulasi**, dan menulis `hasil/paper_log_transaksi.csv`.
Tekan **Ctrl+C** untuk berhenti; status tersimpan dan dilanjutkan saat dijalankan lagi (`--reset` untuk mulai ulang).

### Dashboard untuk kelas
Klik **`4_DASHBOARD.bat`** → browser terbuka di `http://localhost:8501`.
- Mode **Paper trading (harga live)**: harga, harga rata-rata, step terpakai, saldo, nilai akun, target beli/TP/SL,
  grafik, dan riwayat transaksi. Parameter di panel kiri bisa diubah langsung.
- Mode **Backtest**: ubah parameter → hasil & grafik terhitung ulang otomatis.
- Jangan menjalankan `3_PAPER_TRADING.bat` bersamaan dengan dashboard (status keduanya terpisah, tapi bisa membingungkan peserta).

## 4. Cara kerja strategi averaging

Satu **siklus** berjalan seperti ini:

1. **Beli awal** (`beli_awal`, mis. Rp500.000).
2. Jika harga **turun `jarak_step_persen`** (mis. 2%) dari harga beli terakhir → **beli lagi** (1 *step*).
   Karena membeli di harga lebih murah, **harga rata-rata** modal Anda ikut turun.
3. Pembelian tambahan dibatasi **`maks_step_tambahan`** (mis. 5 kali). Setelah itu robot hanya menunggu.
4. Jika harga naik **`take_profit_persen`** (mis. 1,5%) di atas harga rata-rata → **jual semua** (siklus untung).
5. Jika harga turun **`stop_loss_persen`** (mis. 8%) di bawah harga rata-rata → **jual semua** (siklus rugi, **batas rugi**).
   Robot lalu istirahat `jeda_setelah_stop_loss_jam` jam sebelum siklus baru.

Contoh angka (bawaan: beli awal Rp500.000, step 2%, maks 5 step tambahan, TP 1,5%, SL 8%):
modal maksimum yang bisa terpakai dalam satu siklus = 6 × Rp500.000 = **Rp3.000.000** (30% dari saldo Rp10 juta).

### Fee
Fee bawaan = **fee all-in Indodax Pro pasar IDR, jenis taker**, berlaku sejak **25 November 2026**:
**beli 0,2111%** dan **jual 0,4211%** (jual lebih besar karena termasuk PPh final 0,21%).
Sumber: halaman bantuan resmi Indodax (Rincian Biaya Transaksi) dan pengumuman blog Indodax 25 Nov 2026.
Fee bisa berubah; cek angka Anda di Indodax: *Profil & Setting → Informasi Transaksi*, lalu ubah di `config.ini` bagian `[biaya]`.
Karena fee pulang-pergi ±0,63%, take profit kecil (di bawah itu) akan **rugi walau “untung” di grafik**.

### Asumsi simulasi (penting untuk dipahami)
- Backtest memakai candle OHLC. Urutan harga dalam satu candle diperkirakan: candle naik = open→low→high→close,
  candle turun = open→high→low→close. Urutan sebenarnya tidak diketahui.
- Order dianggap terisi penuh di harga tersebut (tanpa *slippage*/kedalaman order book). Di dunia nyata hasilnya bisa lebih buruk.
- Paper trading memakai harga *ask* untuk beli dan *bid* untuk jual dari ticker Indodax.
- “Nilai akhir” menghitung posisi terbuka seolah dijual sekarang (sudah dikurangi fee jual).
- Hasil masa lalu **tidak menjamin** hasil masa depan.

## 5. Risiko — baca sebelum mengajarkan

- **Tidak ada jaminan untung.** Robot hanya mengikuti aturan; ia tidak bisa meramal pasar.
- **Nyangkut saat bearish.** Jika harga turun terus, robot membeli di harga yang terus turun, lalu seluruh modal
  yang dialokasikan terkunci dalam kerugian. Pada data 12 bulan BTC/IDR (harga turun ±41%) posisi robot masih terbuka di akhir periode.
- **Karena itu ada dua batas:** *batas step* (modal yang bisa dipakai tidak tanpa batas) dan *stop loss*
  (rugi dipotong, bukan ditunggu sampai “balik modal” yang mungkin tidak pernah datang).
- **Pengali ukuran > 1** (beli makin besar tiap turun / martingale) bisa terlihat bagus di backtest tertentu,
  tetapi drawdown-nya membesar dan satu rangkaian turun panjang dapat menghabiskan modal. Gunakan hanya untuk diskusi.
- **Backtest ≠ kenyataan** (lihat asumsi di atas).
- **Legalitas:** memakai robot untuk diri sendiri/belajar tidak masalah. Menjual robot, mengelola dana orang lain, atau
  skema rekrutmen/bonus berjenjang/bagi hasil adalah wilayah izin OJK/Bappebti. Untuk *Expert Advisor*,
  pemasaran MLM dan bagi hasil dilarang menurut Perba Bappebti 12/2022. **Kode ini hanya untuk belajar dan pemakaian pribadi.**

## 6. Jika kelak ingin memakai uang sungguhan (TIDAK dibuat sekarang)

Fitur trading sungguhan **sengaja tidak ada** di versi ini. Jika suatu hari dikembangkan, wajib:
1. Pakai API key dengan izin **baca + trade saja**, **izin withdraw dimatikan**, aktifkan **IP whitelist** bila tersedia.
2. Key **tidak boleh** ditulis di kode atau ditempel di chat; simpan sebagai variabel lingkungan.
3. Mulai dengan nominal sangat kecil dan uji lama di paper trading lebih dulu.
4. Pahami pajak dan aturan yang berlaku.

## 7. Pemecahan masalah

| Masalah | Solusi |
|---|---|
| “Python belum terpasang” | Instal Python, centang *Add to PATH*, ulangi. |
| “Gagal mengambil data dari Indodax” | Cek internet; coba lagi beberapa menit. Backtest memakai cache di folder `data/` bila ada. |
| Pasangan tidak ditemukan | Gunakan kode pasangan IDR huruf kecil, mis. `btcidr`, `ethidr`, `solidr`. |
| Dashboard tidak terbuka | Buka manual `http://localhost:8501` di browser. |
| Ingin hasil bersih/ulang | Hapus isi folder `hasil/` dan `data/` (tidak merusak program). |

Uji otomatis logika Indodax: `python tes/tes_strategi.py`. Semua uji sekaligus: `python tes/jalankan_semua_tes.py`.

## 8. Catatan hasil uji di folder `hasil/`
- `backtest_btcidr_365hari.*` dan `skenario_*.png`: hasil backtest nyata (data Indodax, 12 bulan sampai 9 Desember 2026).
- `uji_paper_siklus_*`: contoh paper trading live. Uji ini memakai parameter ekstrem (step 0,03%, take profit 0,06%, fee 0) **hanya agar
  beberapa siklus terjadi dalam beberapa menit**. Pada parameter sekecil itu selisih harga beli (ask) dan jual (bid) bisa lebih besar dari
  take profit, sehingga ada siklus “take profit” yang sebenarnya rugi kecil. Untuk pelajaran, pakai parameter di `config.ini`.


---------------------------------------------------------------------

## 9. Mode Binance Spot Testnet (uang simulasi milik Binance)

Mode ini **benar-benar mengirim order** ke bursa percobaan Binance (`https://testnet.binance.vision`), tetapi dengan
saldo **simulasi gratis**. Cocok untuk melihat robot bekerja seperti di bursa sungguhan (order, pembulatan kuantitas,
filter bursa, fee) tanpa risiko uang asli. Strateginya sama dengan robot Indodax.

**Layar selalu menampilkan banner `[MODE BINANCE TESTNET - UANG SIMULASI]`.** Alamat server dikunci ke Testnet di kode:
tidak ada pengaturan atau variabel lingkungan yang bisa menggantinya ke Binance asli (mainnet).

### 9.1 Membuat API key Testnet (gratis)
1. Buka <https://testnet.binance.vision/> di browser.
2. Klik **Log In with GitHub**, masuk dengan akun GitHub Anda (buat akun GitHub gratis bila belum punya), lalu klik
   **Authorize binance-exchange**. Testnet ini **terpisah** dari akun Binance asli; email/sandi Binance asli **tidak dipakai**.
3. Setelah kembali ke halaman Testnet, di bagian *API Keys* klik **Generate HMAC_SHA256 Key**, beri nama bebas
   (mis. `robot-hredu`), lalu **Generate**.
4. Akan muncul **API Key** dan **Secret Key**. **Salin Secret sekarang** - Secret hanya ditampilkan sekali. Bila terlewat,
   hapus (*Revoke*) key itu dan buat yang baru.
5. **Aktifkan izin trading**: menurut dokumentasi Binance, key baru secara bawaan belum boleh `TRADE`. Buka pengaturan key
   (*API Management*) di halaman Testnet dan centang izin **TRADE** (izin baca akun/USER_DATA biasanya sudah ada). Tanpa ini, order ditolak.
6. Saldo Testnet terisi otomatis (uang simulasi, tidak bisa ditarik keluar). Binance me-reset Testnet berkala (sekitar sebulan sekali tanpa
   pemberitahuan) dan saldo dikembalikan; itu normal. Jika setelah reset robot melaporkan koin tidak ada, jalankan dengan `--reset`.
   (Panduan resmi: pusat bantuan Binance "How to Test Functions on Binance Spot Testnet".)

### 9.2 Mengisi `.env`
1. Di folder proyek, salin `.env.example` menjadi `.env` (PowerShell: `copy .env.example .env`).
2. Buka `.env` dengan Notepad, isi dua baris (tanpa spasi, tanpa tanda kutip):
   ```
   BINANCE_TESTNET_API_KEY=api_key_anda
   BINANCE_TESTNET_API_SECRET=secret_anda
   ```
3. Simpan. **Jangan** kirim, upload, atau tempel isi `.env` di chat/WhatsApp. File `.env` sengaja tidak ikut di file zip.
   Robot tidak pernah menampilkan Secret di layar atau menyimpannya di log.

### 9.3 Mengatur parameter
Edit bagian `[binance_testnet]` di `config.ini`: `pasangan` (BTCUSDT), `beli_awal_usdt` (25), `jarak_step_persen` (2.0),
`pengali_ukuran` (1.0), `maks_step_tambahan` (5), **`maks_modal_usdt` (150)**, `take_profit_persen` (1.5),
`stop_loss_persen` (8.0), `jeda_setelah_stop_loss_jam` (24), `interval_detik` (30).
Pengaman otomatis: robot **menolak membeli** bila total modal satu posisi akan melewati `maks_modal_usdt`, dan
kuantitas order dibulatkan sesuai filter bursa (`LOT_SIZE` stepSize/minQty dan `NOTIONAL` minimum nilai order).

### 9.4 Menjalankan
1. Klik **`5_BINANCE_TESTNET.bat`**. Langkah pertama otomatis `--cek-koneksi`: ping, waktu server, harga, filter bursa, dan
   saldo Testnet (bila key sudah diisi) - **tanpa memasang order**.
2. Jika pengecekan lancar, ketik `y` untuk menjalankan robot. Log transaksi: `hasil/log_binance_testnet.csv`,
   status: `hasil/state_binance_testnet.json`.
3. Manual lewat terminal: `python jalankan_binance_testnet.py --cek-koneksi` dan `python jalankan_binance_testnet.py`
   (opsi `--maks-tick 5`, `--interval 30`, `--pasangan ETHUSDT`, `--reset`).
4. Pemantauan: buka dashboard (`4_DASHBOARD.bat`) lalu pilih mode **Binance Testnet (uang simulasi)**. Halaman ini hanya memantau.

### 9.5 Rem darurat `STOP_ROBOT.txt`
Untuk menghentikan robot **dengan aman**: buat file kosong bernama **`STOP_ROBOT.txt`** di folder proyek (PowerShell:
`New-Item STOP_ROBOT.txt`, atau klik kanan > Baru > Dokumen teks lalu beri nama itu).
Pada putaran berikutnya robot berhenti dan **tidak memasang order apa pun** (posisi yang sudah terbuka dibiarkan apa adanya).
Untuk menjalankan lagi, **hapus** file tersebut. Ctrl+C juga menghentikan robot.

### 9.6 Catatan penting
- Harga dan likuiditas Testnet **belum tentu sama** dengan harga pasar sungguhan (pada uji 11 Des 2026, BTCUSDT di Testnet sekitar 46.600 USDT), dan saldo
  bisa di-reset. Hasil Testnet tidak bisa dipakai menilai untung/rugi strategi; gunanya melatih alur kerja dan teknis robot.
- Fee Testnet mengikuti pengaturan Binance Testnet (umumnya 0,1%). Fee yang dibayar dalam BNB tidak dikonversi di laporan.
- Fitur uang asli (mainnet) **tidak ada** dan tidak akan diaktifkan dari mode ini.
- Bila muncul error `-1021` (jam tidak cocok), robot sudah menyelaraskan jam dengan server; pastikan jam Windows tidak terlalu melenceng.

---------------------------------------------------------------------

## 10. Asisten Analisis AI & Evaluasi Rule-Based

Panel **"🤖 Asisten Analisis AI & Evaluasi Rule-Based"** ada di dashboard untuk **ketiga mode** (Backtest, Paper trading,
Binance Testnet). Fungsinya: membantu siswa **membaca hasil** dan memberi evaluasi belajar dalam Bahasa Indonesia.

> **Eksekusi robot tetap 100% berbasis aturan (rule-based).** AI hanya membaca ringkasan hasil; AI **tidak pernah memasang order**,
> tidak mengubah `config.ini`, dan tidak mengubah file `.env`. Analisis ini alat bantu belajar, **bukan sinyal pasti dan bukan jaminan profit**.

### 10.1 Dua tombol
| Tombol | Cara kerja | Perlu apa? |
|---|---|---|
| **🧮 Evaluasi Otomatis (Rule-Based Offline)** | Dihitung lokal oleh `robot/analisis_ai.py`: untung/rugi, rasio take profit vs stop loss, pengaruh fee, keseimbangan jarak step vs TP vs SL, dan catatan risiko untuk diskusi kelas. | **Tidak perlu** internet, API key, atau kredit. Selalu jalan. |
| **🤖 Analisis dengan AI (ClassAI)** | Mengirim *ringkasan angka* (bukan API key, bukan data akun) ke endpoint ClassAI lalu menampilkan jawabannya (3 bagian: Ringkasan Performa, Evaluasi Aturan Rule-Based, Pelajaran & Catatan Risiko). | Internet + `CLASSAI_API_KEY` di `.env` + kredit ClassAI. |

Jika kunci belum diisi atau kredit habis, dashboard menampilkan pesan ramah *"Kredit AI habis atau API key belum diisi — gunakan tombol
Analisis Offline Rule-Based"*; tombol offline tetap bisa dipakai. Pilihan model ada di panel (bawaan dari `config.ini`):
`deepseek-v4.1-flash` (hemat), `minimax-m3`, `claude-haiku-5.5`, `claude-sonnet-5.5`, `kai-baik`.

### 10.2 Pengaturan (opsional)
1. **`config.ini`**, bagian `[asisten_ai]`: `base_url = https://router.classai.id/v1`, `model = deepseek-v4.1-flash`, `aktif = true`
   (isi `false` untuk menyembunyikan tombol AI; evaluasi offline tetap ada).
2. **`.env`** (hanya jika ingin tombol AI): tambahkan satu baris `CLASSAI_API_KEY=isi_kunci_Anda` (nama cadangan: `AI_API_KEY`).
   Jangan dibagikan atau ditempel di chat. Tanpa baris ini, semua fitur lain (termasuk evaluasi offline) tetap jalan.

### 10.3 Keamanan
- Yang dikirim ke AI hanya angka ringkasan (untung/rugi, jumlah siklus, parameter, fee). **Tidak** ada API key/secret Binance, saldo akun, atau isi `.env`.
- Nilai API key tidak pernah ditampilkan di dashboard maupun di pesan error.
- Uji otomatis: `python tes/tes_analisis_ai.py` (sudah termasuk di `tes/jalankan_semua_tes.py`; tanpa internet & tanpa kunci asli).


---

## 11. Web App gratis di Streamlit Community Cloud (via GitHub)

Dashboard ini siap dipublikasikan sebagai Web App (bisa dibuka dari HP & laptop, bisa "Add to Home Screen").

1. Repo GitHub: `dedy80/robot-trading-hredu` (publik; **tanpa** `.env`, API key, atau token).
2. Buka https://share.streamlit.io/deploy?repository=dedy80/robot-trading-hredu&branch=main&mainModule=dashboard.py , login dengan GitHub, klik **Deploy**.
3. Di Streamlit Cloud, mode awal = **Simulasi Live (Indodax & Binance)** (lihat bagian 11.1); mode **Backtest** tetap tersedia di menu samping. Tombol **Evaluasi Otomatis (Rule-Based Offline)** jalan 100% tanpa secret.
4. (Opsional) Agar tombol AI aktif: App settings -> **Secrets** -> isi `CLASSAI_API_KEY = "..."` (contoh: `.streamlit/secrets.toml.example`). Urutan pembacaan kunci: environment -> `.env` -> `st.secrets`. Karena aplikasi publik, pengunjung bisa memakai kredit AI Anda; kosongkan Secrets bila tidak mau.
5. Mode Binance Testnet hanya memantau robot yang berjalan di komputer sendiri, jadi di cloud hanya menampilkan info "belum ada data". **Jangan** memasukkan kunci Binance ke GitHub/Secrets cloud.
6. File di Streamlit Cloud bersifat sementara (hilang saat app restart/tidur) — wajar untuk demo kelas.

### 11.1 Mode "Simulasi Live (Indodax & Binance)" di Web App

Mode utama Web App: **paper trading live dengan harga asli, saldo 100% virtual**. Tidak terhubung ke akun uang asli dan tidak memerlukan API key.

- **Harga live publik**: Indodax (IDR) dari `https://indodax.com/api/ticker/<pair>` (contoh `btcidr`, `ethidr`, `usdtidr`); Binance (USDT) dari `https://data-api.binance.vision/api/v3/ticker/price` dengan cadangan `https://testnet.binance.vision` (contoh `BTCUSDT`, `ETHUSDT`, `BNBUSDT`, `SOLUSDT`). Alamat Binance ini tidak terkena blokir geografis server Streamlit Cloud (AS).
- **Mesin 100% rule-based**: memakai `robot/strategi.py` yang sama (averaging, batas step, take profit, stop loss). Satuan otomatis Rp (Indodax; saldo awal bawaan Rp10.000.000, fee Indodax dari config) atau USDT (Binance; saldo awal bawaan 1.000 USDT, fee 0,1% beli & 0,1% jual).
- **Kontrol**: tombol **Ambil Harga Live (+1 Tick)** (uji satu per satu di kelas), toggle **Auto-Refresh Live** (tiap 5/10/30 detik, hanya jalan selama halaman dibuka), dan tombol **Reset Simulasi**.
- **Tampilan**: kartu metrik (harga live + sumber, saldo kas, posisi & step, total nilai aset & untung/rugi, terealisasi vs floating), grafik harga dengan penanda beli/jual, tabel riwayat transaksi, dan panel **Asisten Analisis AI & Evaluasi Rule-Based**.
- **Terisolasi per pengunjung**: status disimpan sebagai dict di `st.session_state`; tidak ada file bersama yang ditulis di server (hilang saat halaman ditutup/refresh). Kodenya di `robot/simulasi_live_web.py`; uji: `tes/tes_simulasi_live_web.py` dan bagian mode Simulasi Live di `tes/tes_streamlit_apptest.py`.
- Mode **Paper trading** dan **Binance Testnet** butuh robot yang berjalan terus di PC lokal, sehingga di Web App hanya menampilkan info yang mengarahkan ke mode Simulasi Live.
