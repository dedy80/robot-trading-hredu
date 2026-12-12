"""Mengambil data harga PUBLIK dari Indodax (tanpa API key, hanya membaca).

Endpoint yang dipakai (semuanya publik):
  - Harga live  : https://indodax.com/api/ticker/<pasangan>   contoh: btcidr
  - Candle      : https://indodax.com/tradingview/history_v2  (data OHLC riwayat)
  - Daftar pair : https://indodax.com/api/pairs
Tidak ada satu pun fungsi di file ini yang memesan order atau memakai akun.
"""
from __future__ import annotations
import os
import time
import requests
import pandas as pd

from .konfigurasi import FOLDER_DATA

URL = "https://indodax.com"
HEADER = {"User-Agent": "RobotSimulasiHRedu/1.0 (belajar; hanya baca data publik)"}
MAKS_CANDLE_PER_PERMINTAAN = 600   # Indodax membatasi jumlah candle per permintaan


class ErrorData(Exception):
    """Gagal mengambil data dari Indodax (internet mati / pair salah / dsb)."""


def _get(path: str, params: dict | None = None, coba: int = 3):
    terakhir = None
    for i in range(coba):
        try:
            r = requests.get(URL + path, params=params, headers=HEADER, timeout=20)
            if r.status_code == 200:
                return r.json()
            terakhir = f"HTTP {r.status_code}"
        except (requests.RequestException, ValueError) as e:
            terakhir = str(e)
        time.sleep(1.5 * (i + 1))
    raise ErrorData(f"Gagal mengambil data dari Indodax ({path}): {terakhir}. "
                    "Periksa koneksi internet lalu coba lagi.")


def harga_sekarang(pasangan: str) -> dict:
    """Harga live: last (terakhir), buy (bid tertinggi), sell (ask terendah)."""
    d = _get(f"/api/ticker/{pasangan.lower()}")
    if "ticker" not in d:
        raise ErrorData(f"Pasangan '{pasangan}' tidak ditemukan di Indodax. Contoh yang benar: btcidr")
    t = d["ticker"]
    return {"last": float(t["last"]), "bid": float(t["buy"]), "ask": float(t["sell"]),
            "high": float(t["high"]), "low": float(t["low"]),
            "waktu": int(t["server_time"])}


def daftar_pasangan_idr() -> list[str]:
    d = _get("/api/pairs")
    return sorted(x["id"] for x in d if x.get("base_currency") == "idr")


def ambil_candle(pasangan: str, hari: int = 365, interval_menit: int = 60,
                 pakai_cache: bool = True, cetak=print) -> pd.DataFrame:
    """Ambil candle OHLC. Kolom: waktu (epoch detik UTC), open, high, low, close, volume.
    Data disimpan di folder data/ agar tidak mengunduh ulang terus-menerus."""
    os.makedirs(FOLDER_DATA, exist_ok=True)
    nama = f"candle_{pasangan.lower()}_{interval_menit}m_{hari}h.csv"
    file = os.path.join(FOLDER_DATA, nama)
    if pakai_cache and os.path.exists(file) and time.time() - os.path.getmtime(file) < 6 * 3600:
        return pd.read_csv(file)

    try:
        return _unduh_candle(pasangan, hari, interval_menit, file, cetak)
    except ErrorData:
        # Cadangan: bila Indodax tidak bisa dihubungi (mis. di server cloud) tapi ada data lama, pakai data lama.
        if os.path.exists(file):
            cetak("  ... Indodax tidak terjangkau, memakai data tersimpan.")
            return pd.read_csv(file)
        raise


def _unduh_candle(pasangan: str, hari: int, interval_menit: int, file: str, cetak) -> pd.DataFrame:
    sekarang = int(time.time())
    mulai = sekarang - hari * 86400
    detik_per_candle = interval_menit * 60
    lebar = MAKS_CANDLE_PER_PERMINTAAN * detik_per_candle   # lebar satu "halaman"
    semua: dict[int, list] = {}
    awal = mulai
    while awal < sekarang:
        akhir = min(awal + lebar, sekarang)
        data = _get("/tradingview/history_v2", {
            "symbol": pasangan.upper(), "tf": str(interval_menit),
            "from": awal, "to": akhir})
        if isinstance(data, dict):   # biasanya berisi pesan error
            raise ErrorData(f"Indodax menolak permintaan candle untuk '{pasangan}': {data}")
        for c in data:
            semua[int(c["Time"])] = [int(c["Time"]), float(c["Open"]), float(c["High"]),
                                     float(c["Low"]), float(c["Close"]), float(c["Volume"])]
        cetak(f"  ... unduh data {pasangan.upper()}: {len(semua)} candle")
        awal = akhir
    if not semua:
        raise ErrorData(f"Tidak ada data candle untuk '{pasangan}'.")
    df = pd.DataFrame(sorted(semua.values()),
                      columns=["waktu", "open", "high", "low", "close", "volume"])
    df.to_csv(file, index=False)
    return df
