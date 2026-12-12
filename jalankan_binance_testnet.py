"""MODE BINANCE SPOT TESTNET (uang simulasi milik Binance, bukan uang asli).

  python jalankan_binance_testnet.py --cek-koneksi    cek ping + harga + saldo (TANPA pasang order)
  python jalankan_binance_testnet.py                  jalankan robot (hentikan: Ctrl+C atau buat STOP_ROBOT.txt)
Opsi: --maks-tick 10  --interval 30  --reset  --pasangan ETHUSDT
API key dibaca dari file .env (lihat .env.example). Secret tidak pernah ditampilkan.
"""
import argparse
import sys
import time

from robot.konfigurasi import muat_parameter_binance
from robot.binance_testnet import (BinanceTestnetClient, ErrorBinance, muat_kunci, BANNER,
                                   BASE_URL_TESTNET, ambil_filter)
from robot.binance_bot import RobotBinanceTestnet, wib_detik, rem_darurat_aktif, FILE_STOP, FILE_LOG


def cek_koneksi(klien: BinanceTestnetClient, pasangan: str) -> int:
    print(f"Server dikunci ke : {klien.base_url}")
    try:
        klien.ping()
        print("1. ping           : OK")
        selisih = klien.sinkron_waktu()
        print(f"2. waktu server   : OK (selisih jam PC {selisih} ms)")
        print(f"3. harga {pasangan:<9}: {klien.ticker_price(pasangan):,.2f}")
        f = ambil_filter(klien.exchange_info(pasangan))
        print(f"4. filter bursa   : stepSize {f['step_size']}, minQty {f['min_qty']}, minNotional {f['min_notional']} "
              f"({f['status']})")
    except ErrorBinance as e:
        print("GAGAL:", e); return 1
    if not klien.punya_kunci:
        print("5. saldo          : DILEWATI - API key Testnet belum diisi di file .env (lihat README / .env.example)")
        return 0
    try:
        akun = klien.account()
        saldo = [(b["asset"], b["free"]) for b in akun.get("balances", []) if float(b["free"]) > 0]
        print("5. akun/saldo     : OK (kunci valid)  izin trading:", akun.get("canTrade"))
        for aset, free in sorted(saldo)[:10]:
            print(f"     {aset:<6} {free}")
        if len(saldo) > 10:
            print(f"     ... dan {len(saldo) - 10} aset lain")
    except ErrorBinance as e:
        print("5. akun/saldo     : GAGAL -", e)
        return 2
    return 0


def main():
    a = argparse.ArgumentParser(description="Robot averaging di Binance Spot Testnet (uang simulasi).")
    a.add_argument("--cek-koneksi", action="store_true", help="cek ping, harga, saldo tanpa pasang order")
    a.add_argument("--maks-tick", type=int, default=0, help="berhenti setelah sekian putaran (0 = terus)")
    a.add_argument("--interval", type=int); a.add_argument("--pasangan")
    a.add_argument("--reset", action="store_true", help="hapus state lama (mulai bersih)")
    arg = a.parse_args()
    print(BANNER)
    try:
        p = muat_parameter_binance()
    except (ValueError, FileNotFoundError) as e:
        print("GAGAL:", e); sys.exit(1)
    if arg.pasangan:
        p.pasangan = arg.pasangan.upper()
    if arg.interval:
        p.interval_detik = arg.interval
    kunci = muat_kunci()
    klien = BinanceTestnetClient(*(kunci if kunci else (None, None)))
    if arg.cek_koneksi:
        sys.exit(cek_koneksi(klien, p.pasangan))
    if not kunci:
        print("GAGAL: API key Testnet belum diisi. Salin .env.example menjadi .env lalu isi key dari "
              "https://testnet.binance.vision/ (panduan di README.md).")
        sys.exit(1)
    for w in p.validasi():
        print("PERINGATAN:", w)
    try:
        klien.sinkron_waktu()
        bot = RobotBinanceTestnet(klien, p, reset=arg.reset)
        klien.account()   # uji kunci sebelum mulai
    except ErrorBinance as e:
        print("GAGAL:", e); sys.exit(1)
    print(f"Server: {BASE_URL_TESTNET} | Pasangan {p.pasangan} | cek tiap {p.interval_detik} detik")
    print(f"Modal maksimal: {p.maks_modal_usdt:,.2f} USDT | Rem darurat: buat file {FILE_STOP}")
    print(f"Log: {FILE_LOG}\n")
    n = 0
    try:
        while True:
            if rem_darurat_aktif():
                bot.tick()
                print(f"[{wib_detik(int(time.time()))}] REM DARURAT: file STOP_ROBOT.txt ditemukan. "
                      "Robot berhenti tanpa memasang order baru. Hapus file itu untuk menjalankan lagi.")
                break
            try:
                baru = bot.tick()
                r = bot.ringkasan()
                print(f"[{wib_detik(int(time.time()))}] {p.pasangan} {r['harga']:,.2f} | step {r['step_dipakai']}/{r['step_maks']} "
                      f"| rata2 {r['harga_rata2']:,.2f} | modal {r['modal_terpakai']:,.2f}/{r['maks_modal']:,.2f} USDT "
                      f"| U/R posisi {r['untung_rugi_posisi']:+,.2f}")
                for t in baru:
                    print(f"   >>> {t['aksi']} ({t['alasan']}) {t['koin']:.8f} @ {t['harga']:,.2f} = {t['usdt']:,.2f} USDT, "
                          f"untung/rugi {t['untung_rugi_usdt']:+,.4f}")
            except ErrorBinance as e:
                print(f"[{wib_detik(int(time.time()))}] Gangguan: {e} (coba lagi putaran berikutnya)")
            n += 1
            if arg.maks_tick and n >= arg.maks_tick:
                break
            time.sleep(p.interval_detik)
    except KeyboardInterrupt:
        print("\nDihentikan. Status tersimpan.")
    bot.simpan()
    r = bot.ringkasan()
    print(f"\nRingkasan: terealisasi {r['untung_rugi_terealisasi']:+,.4f} USDT, siklus TP {r['siklus_tp']}, SL {r['siklus_sl']}, "
          f"fee {r['fee']:,.4f} USDT. {BANNER}")


if __name__ == "__main__":
    main()
