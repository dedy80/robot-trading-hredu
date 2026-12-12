"""MODE 2: Paper trading dengan harga LIVE Indodax (saldo simulasi).
Cara pakai:  python jalankan_paper.py        (hentikan dengan Ctrl+C)
Opsi:  --fee-beli 0 --fee-jual 0 (hanya utk uji)  --interval 30  --maks-tick 20  --reset  --pasangan btcidr  --step 2 --tp 1.5 --sl 8
"""
import argparse
import sys
import time

from robot.konfigurasi import muat_parameter
from robot.paper import PaperTrader, wib_detik
from robot import strategi


def rp(x):
    return ("-" if x < 0 else "") + f"Rp{abs(x):,.0f}".replace(",", ".")


def main():
    a = argparse.ArgumentParser(description="Paper trading robot averaging (SIMULASI).")
    a.add_argument("--interval", type=int); a.add_argument("--maks-tick", type=int, default=0,
                   help="berhenti setelah sekian putaran (0 = terus sampai Ctrl+C)")
    a.add_argument("--reset", action="store_true", help="mulai dari awal (hapus status & log lama)")
    a.add_argument("--pasangan"); a.add_argument("--step", type=float)
    a.add_argument("--tp", type=float); a.add_argument("--sl", type=float)
    a.add_argument("--beli-awal", type=float); a.add_argument("--maks-step", type=int)
    a.add_argument("--fee-beli", type=float); a.add_argument("--fee-jual", type=float)
    a.add_argument("--awalan", default="paper", help="awalan nama file status/log")
    arg = a.parse_args()
    try:
        p = muat_parameter()
    except (ValueError, FileNotFoundError) as e:
        print("GAGAL:", e); sys.exit(1)
    ubah = {"interval_detik": arg.interval, "pasangan": arg.pasangan, "jarak_step_persen": arg.step,
            "take_profit_persen": arg.tp, "stop_loss_persen": arg.sl, "beli_awal": arg.beli_awal,
            "maks_step_tambahan": arg.maks_step,
            "fee_beli_persen": arg.fee_beli, "fee_jual_persen": arg.fee_jual}
    p = p.salin(**{k: v for k, v in ubah.items() if v is not None})
    p.pasangan = p.pasangan.lower()
    for w in p.validasi():
        print("PERINGATAN:", w)
    bot = PaperTrader(p, awalan=arg.awalan, reset=arg.reset)
    print(f"PAPER TRADING {p.pasangan.upper()} - SIMULASI, tanpa uang sungguhan. Tekan Ctrl+C untuk berhenti.")
    print(f"Saldo simulasi: {rp(bot.state['saldo'])} | cek harga tiap {p.interval_detik} detik")
    print(f"Log transaksi : {bot.file_log}\n")
    n = 0
    try:
        while True:
            baru = bot.tick()
            n += 1
            if bot.error_terakhir:
                print(f"[{wib_detik(int(time.time()))}] Gagal ambil harga ({bot.error_terakhir}). Coba lagi nanti...")
            else:
                r = bot.ringkasan()
                print(f"[{wib_detik(int(time.time()))}] harga {rp(r['harga'])} | step {r['step_dipakai']}/{r['step_maks']} "
                      f"| rata2 {rp(r['harga_rata2'])} | saldo {rp(r['saldo'])} | nilai akun {rp(r['nilai_akun'])} "
                      f"({r['untung_rugi_persen']:+.3f}%)")
            for t in baru:
                print(f"   >>> {t['aksi']} ({t['alasan']}) {t['koin']:.8f} koin @ {rp(t['harga'])} "
                      f"= {rp(t['rupiah'])}, fee {rp(t['fee'])}, untung/rugi {rp(t['untung_rugi'])}")
            if arg.maks_tick and n >= arg.maks_tick:
                break
            time.sleep(p.interval_detik)
    except KeyboardInterrupt:
        print("\nDihentikan. Status tersimpan; jalankan lagi untuk melanjutkan.")
    r = bot.ringkasan()
    print(f"\nRingkasan: nilai akun {rp(r['nilai_akun'])} ({r['untung_rugi_persen']:+.3f}%), "
          f"siklus TP {r['siklus_tp']}, SL {r['siklus_sl']}, total fee {rp(r['total_fee'])}")


if __name__ == "__main__":
    main()
