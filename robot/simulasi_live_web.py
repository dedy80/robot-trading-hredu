"""SIMULASI PAPER TRADING LIVE untuk Web App (Indodax IDR & Binance USDT).

- Harga live diambil dari API PUBLIK (tanpa API key, tanpa akun):
    Indodax : https://indodax.com/api/ticker/<pair>                    contoh: btcidr
    Binance : https://data-api.binance.vision/api/v3/ticker/price?symbol=<SIMBOL>   contoh: BTCUSDT
              (cadangan: https://testnet.binance.vision/api/v3/ticker/price?symbol=<SIMBOL>)
- Saldo 100% virtual. Tidak ada order sungguhan, tidak ada koneksi ke akun uang asli.
- Mesin keputusan = StrategiAveraging yang sama (robot/strategi.py) -> 100% rule-based.
- Seluruh status disimpan sebagai dict di st.session_state (terisolasi per pengunjung);
  modul ini TIDAK menulis file apa pun.
"""
from __future__ import annotations
import re
import time
from datetime import datetime, timezone, timedelta

import requests

from .konfigurasi import Parameter
from . import strategi
from . import analisis_ai

WIB = timezone(timedelta(hours=7))
HEADER = {"User-Agent": "RobotSimulasiHRedu/1.2 (belajar; hanya baca harga publik)"}
TIMEOUT = 10

URL_INDODAX = "https://indodax.com/api/ticker/{pair}"
URL_BINANCE_UTAMA = "https://data-api.binance.vision/api/v3/ticker/price"
URL_BINANCE_CADANGAN = "https://testnet.binance.vision/api/v3/ticker/price"

BURSA_INDODAX = "Indodax (IDR)"
BURSA_BINANCE = "Binance (USDT)"
DAFTAR_BURSA = [BURSA_INDODAX, BURSA_BINANCE]

PASANGAN = {
    BURSA_INDODAX: ["btcidr", "ethidr", "usdtidr", "solidr", "bnbidr", "xrpidr", "dogeidr"],
    BURSA_BINANCE: ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT"],
}

# Nilai bawaan per bursa (aman untuk belajar). fee Indodax = nilai config (all-in taker); Binance spot 0,1% / 0,1%.
BAWAAN = {
    BURSA_INDODAX: dict(mata_uang="Rp", saldo_awal=10_000_000.0, beli_awal=500_000.0, min_order=25_000.0,
                        fee_beli_persen=0.2111, fee_jual_persen=0.4211),
    BURSA_BINANCE: dict(mata_uang="USDT", saldo_awal=1_000.0, beli_awal=100.0, min_order=5.0,
                        fee_beli_persen=0.1, fee_jual_persen=0.1),
}
BAWAAN_STRATEGI = dict(jarak_step_persen=2.0, pengali_ukuran=1.0, maks_step_tambahan=5,
                       take_profit_persen=1.5, stop_loss_persen=8.0, jeda_setelah_stop_loss_jam=0.0)

CATATAN_SIMULASI = ("100% simulasi saldo virtual memakai harga live publik Indodax / Binance — tidak terhubung ke "
                    "akun uang asli dan tidak memerlukan API key.")

MAKS_RIWAYAT_HARGA = 1500
MAKS_TRANSAKSI = 500


class ErrorHargaLive(Exception):
    """Gagal mengambil harga live publik (internet/pair salah/diblokir)."""


# ---------------------------------------------------------------- ambil harga publik
def _json(url: str, params: dict | None, get) -> dict:
    try:
        r = get(url, params=params, headers=HEADER, timeout=TIMEOUT)
    except Exception as e:                      # requests.RequestException atau mock
        raise ErrorHargaLive(f"koneksi gagal ({type(e).__name__})")
    if getattr(r, "status_code", 200) != 200:
        raise ErrorHargaLive(f"HTTP {r.status_code}")
    try:
        return r.json()
    except ValueError:
        raise ErrorHargaLive("jawaban bukan JSON")


def ambil_harga_indodax(pair: str, get=requests.get) -> dict:
    """Harga live publik Indodax (IDR). Mengembalikan {'last','bid','ask','sumber'}."""
    pair = (pair or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9]{2,12}idr", pair):
        raise ErrorHargaLive(f"Pasangan Indodax tidak valid: {pair!r} (contoh: btcidr)")
    try:
        d = _json(URL_INDODAX.format(pair=pair), None, get)
        t = d["ticker"]
        last = float(t["last"])
        if last <= 0:
            raise ValueError("harga <= 0")
        return {"last": last, "bid": float(t.get("buy") or last), "ask": float(t.get("sell") or last),
                "sumber": "Indodax"}
    except ErrorHargaLive as e:
        raise ErrorHargaLive(f"Gagal mengambil harga Indodax {pair}: {e}")
    except (KeyError, TypeError, ValueError):
        raise ErrorHargaLive(f"Gagal mengambil harga Indodax {pair}: data tidak dikenali / pasangan tidak ada.")


def ambil_harga_binance(simbol: str, get=requests.get) -> dict:
    """Harga live publik Binance (USDT): data-api.binance.vision, cadangan testnet.binance.vision."""
    simbol = (simbol or "").strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{5,15}", simbol):
        raise ErrorHargaLive(f"Simbol Binance tidak valid: {simbol!r} (contoh: BTCUSDT)")
    galat = []
    for url, nama in ((URL_BINANCE_UTAMA, "Binance (data-api)"), (URL_BINANCE_CADANGAN, "Binance (testnet, cadangan)")):
        try:
            d = _json(url, {"symbol": simbol}, get)
            harga = float(d["price"])
            if harga <= 0:
                raise ValueError("harga <= 0")
            return {"last": harga, "bid": harga, "ask": harga, "sumber": nama}
        except ErrorHargaLive as e:
            galat.append(f"{nama}: {e}")
        except (KeyError, TypeError, ValueError):
            galat.append(f"{nama}: data tidak dikenali")
    raise ErrorHargaLive(f"Gagal mengambil harga Binance {simbol} -> " + "; ".join(galat))


def ambil_harga(bursa: str, pasangan: str, get=requests.get) -> dict:
    if bursa == BURSA_INDODAX:
        return ambil_harga_indodax(pasangan, get)
    if bursa == BURSA_BINANCE:
        return ambil_harga_binance(pasangan, get)
    raise ErrorHargaLive(f"Bursa tidak dikenal: {bursa}")


# ---------------------------------------------------------------- sesi (dict)
def wib_sekarang_str() -> str:
    return datetime.now(WIB).strftime("%Y-%m-%d %H:%M:%S")


def _ts_dari_str(waktu_str: str | None) -> int:
    if not waktu_str:
        return int(time.time())
    return int(datetime.strptime(waktu_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=WIB).timestamp())


def buat_parameter(bursa: str, pasangan: str, **ubah) -> Parameter:
    b = BAWAAN[bursa]
    nilai = {**BAWAAN_STRATEGI, **{k: v for k, v in b.items() if k != "mata_uang"}, **ubah}
    nilai["maks_step_tambahan"] = int(nilai["maks_step_tambahan"])
    return Parameter(pasangan=pasangan, **nilai)


def buat_sesi(bursa: str = BURSA_INDODAX, pasangan: str | None = None, **ubah) -> dict:
    """Sesi baru (dict polos, aman disimpan di st.session_state)."""
    if bursa not in BAWAAN:
        raise ValueError(f"Bursa tidak dikenal: {bursa}")
    pasangan = pasangan or PASANGAN[bursa][0]
    p = buat_parameter(bursa, pasangan, **ubah)
    return {
        "bursa": bursa, "pasangan": pasangan, "mata_uang": BAWAAN[bursa]["mata_uang"],
        "p": p, "state": strategi.state_baru(p.saldo_awal),
        "riwayat_harga": [], "riwayat_avg": [], "transaksi": [],
        "harga_terakhir": None, "sumber": "", "error": None,
        "waktu_terakhir": "", "tick_ke": 0, "tick_epoch": 0.0,
    }


def perbarui_parameter(sesi: dict, **ubah) -> None:
    """Parameter baru berlaku untuk keputusan berikutnya. Saldo awal hanya berubah jika belum ada pembelian."""
    saldo_baru = ubah.get("saldo_awal")
    sesi["p"] = sesi["p"].salin(**ubah)
    if saldo_baru is not None and sesi["state"]["jumlah_beli"] == 0 and float(saldo_baru) != sesi["state"]["saldo_awal"]:
        sesi["state"] = strategi.state_baru(float(saldo_baru))


def validasi_sesi(sesi: dict) -> list[str]:
    p, mu = sesi["p"], sesi["mata_uang"]
    f = lambda x: format_uang(x, mu)
    out = []
    if p.saldo_awal <= 0:
        out.append("Saldo awal harus lebih dari 0.")
    if p.beli_awal < p.min_order:
        out.append(f"Beli awal ({f(p.beli_awal)}) di bawah order minimum ({f(p.min_order)}).")
    if p.jarak_step_persen <= 0 or p.take_profit_persen <= 0 or p.stop_loss_persen <= 0:
        out.append("Jarak step, take profit, dan stop loss harus lebih dari 0% (batas rugi WAJIB ada).")
    if p.modal_maksimal() > p.saldo_awal:
        out.append(f"Modal maksimal yang dibutuhkan ({f(p.modal_maksimal())}) lebih besar dari saldo ({f(p.saldo_awal)}); "
                   "step terakhir mungkin tidak bisa dibeli.")
    if p.take_profit_persen <= p.fee_beli_persen + p.fee_jual_persen:
        out.append("Take profit lebih kecil dari total fee beli+jual; hasil bersih bisa rugi.")
    return out


def format_uang(x: float, mu: str) -> str:
    if mu == "Rp":
        return ("-" if x < 0 else "") + f"Rp{abs(x):,.0f}".replace(",", ".")
    teks = f"{x:,.2f}".replace(",", "#").replace(".", ",").replace("#", ".")
    return f"{teks} {mu}"


# ---------------------------------------------------------------- satu siklus
def proses_tick_live(sesi: dict, harga, waktu_str: str | None = None) -> list[dict]:
    """Jalankan 1 siklus evaluasi strategi rule-based pada 1 harga live.
    harga: angka (last) atau dict {'last','bid','ask'}. Mengembalikan transaksi baru (0 atau 1)."""
    if isinstance(harga, dict):
        last, bid, ask = float(harga["last"]), harga.get("bid"), harga.get("ask")
        sumber = harga.get("sumber", "")
    else:
        last, bid, ask, sumber = float(harga), None, None, ""
    if last <= 0:
        raise ValueError("Harga harus lebih dari 0.")
    waktu_str = waktu_str or wib_sekarang_str()
    ts = _ts_dari_str(waktu_str)
    baru = strategi.proses_harga(sesi["state"], sesi["p"], ts, last, ask=ask, bid=bid)
    sesi["harga_terakhir"] = last
    sesi["waktu_terakhir"] = waktu_str
    if sumber:
        sesi["sumber"] = sumber
    sesi["tick_ke"] += 1
    sesi["riwayat_harga"].append((ts, last))
    sesi["riwayat_avg"].append((ts, strategi.harga_rata_rata(sesi["state"])))
    for t in baru:
        t["waktu_wib"] = waktu_str
        t["bursa"] = sesi["bursa"]
        t["mata_uang"] = sesi["mata_uang"]
        sesi["transaksi"].append(t)
    del sesi["riwayat_harga"][:-MAKS_RIWAYAT_HARGA]
    del sesi["riwayat_avg"][:-MAKS_RIWAYAT_HARGA]
    del sesi["transaksi"][:-MAKS_TRANSAKSI]
    return baru


def ambil_dan_proses(sesi: dict, ambil=None) -> list[dict]:
    """Ambil harga live publik lalu proses 1 tick. Jika gagal, sesi['error'] diisi dan tidak ada transaksi."""
    sesi["tick_epoch"] = time.time()
    ambil = ambil or ambil_harga
    try:
        h = ambil(sesi["bursa"], sesi["pasangan"])
    except ErrorHargaLive as e:
        sesi["error"] = str(e)
        return []
    except Exception as e:
        sesi["error"] = f"Gagal mengambil harga: {type(e).__name__}"
        return []
    sesi["error"] = None
    return proses_tick_live(sesi, h)


# ---------------------------------------------------------------- ringkasan
def ringkasan_live(sesi: dict) -> dict:
    s, p = sesi["state"], sesi["p"]
    harga = sesi["harga_terakhir"] or 0.0
    fj = p.fee_jual_persen / 100
    nilai_koin = s["koin"] * harga * (1 - fj)
    nilai_aset = s["saldo"] + nilai_koin
    total = nilai_aset - s["saldo_awal"]
    real = sum(t["untung_rugi"] for t in sesi["transaksi"] if t["aksi"] == "JUAL")
    floating = (nilai_koin - s["modal_posisi"]) if s["koin"] > 0 else 0.0
    avg = strategi.harga_rata_rata(s)
    return {
        "mata_uang": sesi["mata_uang"], "bursa": sesi["bursa"], "pasangan": sesi["pasangan"],
        "harga": harga, "sumber": sesi["sumber"], "saldo": s["saldo"], "koin": s["koin"], "harga_rata2": avg,
        "step_dipakai": s["step_dipakai"], "step_maks": p.maks_step_tambahan + 1,
        "modal_posisi": s["modal_posisi"], "nilai_aset": nilai_aset,
        "untung_rugi": total, "untung_rugi_persen": (total / s["saldo_awal"] * 100) if s["saldo_awal"] else 0.0,
        "untung_rugi_terealisasi": real, "untung_rugi_floating": floating,
        "siklus_tp": s["siklus_tp"], "siklus_sl": s["siklus_sl"], "total_fee": s["total_fee"],
        "jumlah_beli": s["jumlah_beli"], "jumlah_jual": s["jumlah_jual"],
        "jumlah_transaksi": len(sesi["transaksi"]), "maks_drawdown_persen": s["maks_drawdown_persen"],
        "target": strategi.target_harga(s, p), "tick_ke": sesi["tick_ke"],
    }


def ringkasan_untuk_ai(sesi: dict) -> dict:
    """Ringkasan seragam (daftar putih) untuk panel Asisten Analisis AI. Hanya angka ringkas, tanpa data rahasia."""
    r, p = ringkasan_live(sesi), sesi["p"]
    nama = "Indodax" if sesi["bursa"] == BURSA_INDODAX else "Binance"
    return analisis_ai.bersihkan_ringkasan({
        "mode": f"Simulasi Live {nama}", "pasangan": sesi["pasangan"].upper(), "mata_uang": sesi["mata_uang"],
        "saldo_awal": p.saldo_awal, "untung_rugi": r["untung_rugi"], "untung_rugi_persen": r["untung_rugi_persen"],
        "untung_rugi_terealisasi": r["untung_rugi_terealisasi"],
        "jumlah_transaksi": r["jumlah_transaksi"], "jumlah_beli": r["jumlah_beli"], "jumlah_jual": r["jumlah_jual"],
        "siklus_tp": r["siklus_tp"], "siklus_sl": r["siklus_sl"], "total_fee": r["total_fee"],
        "maks_drawdown_persen": r["maks_drawdown_persen"], "step_tertinggi": sesi["state"]["step_tertinggi"],
        "step_maks": r["step_maks"], "posisi_terbuka": r["koin"] > 0,
        "jarak_step_persen": p.jarak_step_persen, "take_profit_persen": p.take_profit_persen,
        "stop_loss_persen": p.stop_loss_persen, "fee_beli_persen": p.fee_beli_persen,
        "fee_jual_persen": p.fee_jual_persen, "pengali_ukuran": p.pengali_ukuran,
        "modal_maksimal": p.modal_maksimal(),
    })
