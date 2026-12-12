"""MODE 1: Backtest. Cara pakai:  python jalankan_backtest.py
Opsi tambahan (boleh dikosongkan, default dari config.ini):
  --pasangan ethidr   --hari 180   --interval 60   --step 2.5   --tp 2   --sl 10
  --maks-step 4       --beli-awal 500000           --saldo 10000000   --nama hasil_saya
"""
import argparse
import os
import sys
import csv

from robot.konfigurasi import muat_parameter, FOLDER_HASIL
from robot.indodax import ambil_candle, ErrorData
from robot.backtest import jalankan_backtest, teks_ringkasan, wib
from robot.grafik import grafik_backtest


def main():
    a = argparse.ArgumentParser(description="Backtest robot averaging (SIMULASI).")
    a.add_argument("--pasangan"); a.add_argument("--hari", type=int)
    a.add_argument("--interval", type=int); a.add_argument("--step", type=float)
    a.add_argument("--tp", type=float); a.add_argument("--sl", type=float)
    a.add_argument("--maks-step", type=int); a.add_argument("--beli-awal", type=float)
    a.add_argument("--saldo", type=float); a.add_argument("--pengali", type=float)
    a.add_argument("--nama", default=None, help="awalan nama file hasil")
    arg = a.parse_args()
    try:
        p = muat_parameter()
        ubah = {"pasangan": arg.pasangan, "lama_hari": arg.hari, "interval_menit": arg.interval,
                "jarak_step_persen": arg.step, "take_profit_persen": arg.tp,
                "stop_loss_persen": arg.sl, "maks_step_tambahan": arg.maks_step,
                "beli_awal": arg.beli_awal, "saldo_awal": arg.saldo, "pengali_ukuran": arg.pengali}
        p = p.salin(**{k: v for k, v in ubah.items() if v is not None})
        p.pasangan = p.pasangan.lower()
        for w in p.validasi():
            print("PERINGATAN:", w)
        print(f"Mengambil data {p.pasangan.upper()} {p.lama_hari} hari (candle {p.interval_menit} menit)...")
        df = ambil_candle(p.pasangan, p.lama_hari, p.interval_menit)
    except (ErrorData, ValueError, FileNotFoundError) as e:
        print("GAGAL:", e); sys.exit(1)

    hasil = jalankan_backtest(df, p)
    print(teks_ringkasan(hasil["ringkasan"], p))
    os.makedirs(FOLDER_HASIL, exist_ok=True)
    nama = arg.nama or f"backtest_{p.pasangan}_{p.lama_hari}hari"
    png = grafik_backtest(df, hasil, p, os.path.join(FOLDER_HASIL, nama + ".png"))
    kolom = ["waktu", "waktu_wib", "aksi", "alasan", "harga", "koin", "rupiah", "fee",
             "step", "harga_rata2", "untung_rugi", "saldo_setelah"]
    with open(os.path.join(FOLDER_HASIL, nama + "_transaksi.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=kolom); w.writeheader()
        for t in hasil["transaksi"]:
            w.writerow({**t, "waktu_wib": wib(t["waktu"])})
    with open(os.path.join(FOLDER_HASIL, nama + "_ringkasan.txt"), "w", encoding="utf-8") as f:
        f.write(teks_ringkasan(hasil["ringkasan"], p) + "\n\nParameter: " + str(p.sebagai_dict()) + "\n")
    print(f"\nGrafik tersimpan : {png}")
    print(f"Log transaksi    : {os.path.join(FOLDER_HASIL, nama + '_transaksi.csv')}")


if __name__ == "__main__":
    main()
