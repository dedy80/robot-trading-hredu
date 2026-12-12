"""Menjalankan beberapa skenario backtest untuk Panduan Mengajar. Hasil -> hasil/skenario_kelas.json
Jalankan:  python tes/skenario_kelas.py"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot.konfigurasi import muat_parameter, FOLDER_HASIL
from robot.indodax import ambil_candle
from robot.backtest import jalankan_backtest
from robot.grafik import grafik_backtest

dasar = muat_parameter()
S = [
 ("A_btc_12bulan_default", "A. BTC/IDR 12 bulan, parameter bawaan", dict(), 365, "btcidr"),
 ("B_btc_tanpa_stoploss", "B. BTC/IDR 12 bulan, stop loss dilonggarkan ke 90% (praktis tanpa batas rugi)", dict(stop_loss_persen=90), 365, "btcidr"),
 ("C_btc_pengali15", "C. BTC/IDR 12 bulan, ukuran beli membesar x1,5 per step (martingale)", dict(pengali_ukuran=1.5, saldo_awal=10_000_000), 365, "btcidr"),
 ("D_btc_6bulan_terakhir", "D. BTC/IDR 6 bulan terakhir, parameter bawaan", dict(), 180, "btcidr"),
 ("E_btc_3bulan_terakhir", "E. BTC/IDR 3 bulan terakhir, parameter bawaan", dict(), 90, "btcidr"),
 ("F_eth_12bulan", "F. ETH/IDR 12 bulan, parameter bawaan", dict(), 365, "ethidr"),
 ("G_btc_step1_maks10", "G. BTC/IDR 12 bulan, step 1%, maks 10 step tambahan", dict(jarak_step_persen=1.0, maks_step_tambahan=10, stop_loss_persen=12), 365, "btcidr"),
]
keluar = []
for kode, judul, ubah, hari, pas in S:
    p = dasar.salin(pasangan=pas, lama_hari=hari, **ubah)
    df = ambil_candle(pas, hari, p.interval_menit, cetak=lambda *_: None)
    h = jalankan_backtest(df, p)
    png = os.path.join(FOLDER_HASIL, f"skenario_{kode}.png")
    grafik_backtest(df, h, p, png)
    r = h["ringkasan"]; r.update(kode=kode, judul=judul, png=png, param=p.sebagai_dict())
    keluar.append(r)
    print(f"{kode:26s} U/R {r['untung_rugi']:>12,.0f} ({r['untung_rugi_persen']:+.2f}%) harga {r['perubahan_harga_persen']:+.1f}% "
          f"DD {r['maks_drawdown_persen']:.2f}% trx {r['jumlah_transaksi']} TP {r['siklus_tp']} SL {r['siklus_sl']} step {r['step_tertinggi']} "
          f"terbuka {r['posisi_terbuka']}")
with open(os.path.join(FOLDER_HASIL, "skenario_kelas.json"), "w", encoding="utf-8") as f:
    json.dump(keluar, f, indent=1, ensure_ascii=False)
