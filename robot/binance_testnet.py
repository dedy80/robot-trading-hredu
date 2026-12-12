"""Client REST BINANCE SPOT TESTNET (uang simulasi milik Binance).

KEAMANAN:
 - Alamat server DIKUNCI ke https://testnet.binance.vision. Tidak ada parameter/variabel
   lingkungan untuk menggantinya, dan redirect ke alamat lain ditolak. Jadi kode ini tidak
   bisa tersambung ke Binance asli (mainnet).
 - API key & secret hanya dibaca dari environment variable atau file .env lokal.
   Secret TIDAK PERNAH dicetak, ditulis ke log, atau disimpan di file state.
 - Tidak ada fungsi withdraw/transfer sama sekali.
"""
from __future__ import annotations
import hashlib
import hmac
import os
import time
from decimal import Decimal, ROUND_DOWN
from urllib.parse import urlencode, urlparse

import requests

from .konfigurasi import FOLDER_PROYEK

BASE_URL_TESTNET = "https://testnet.binance.vision"   # DIKUNCI - jangan diubah
HOST_DIIZINKAN = "testnet.binance.vision"
BANNER = "[MODE BINANCE TESTNET - UANG SIMULASI]"
ENV_KEY = "BINANCE_TESTNET_API_KEY"
ENV_SECRET = "BINANCE_TESTNET_API_SECRET"
HEADER = {"User-Agent": "RobotSimulasiHRedu/1.1 (binance spot testnet)"}


class ErrorBinance(Exception):
    """Kesalahan dari/ke Binance Testnet. Pesan tidak pernah memuat secret."""


# ---------------------------------------------------------------- kunci
def baca_file_env(path: str | None = None) -> dict:
    """Baca file .env sederhana (KEY=VALUE). Tidak butuh pustaka tambahan."""
    path = path or os.path.join(FOLDER_PROYEK, ".env")
    hasil = {}
    if not os.path.exists(path):
        return hasil
    with open(path, encoding="utf-8-sig") as f:
        for baris in f:
            baris = baris.strip()
            if not baris or baris.startswith("#") or "=" not in baris:
                continue
            k, v = baris.split("=", 1)
            v = v.strip().strip('"').strip("'")
            hasil[k.strip()] = v
    return hasil


def muat_kunci(path_env: str | None = None) -> tuple[str, str] | None:
    """Ambil (api_key, secret). Prioritas: environment variable, lalu file .env.
    Mengembalikan None jika belum diisi (atau masih berisi teks contoh)."""
    env = baca_file_env(path_env)
    key = os.environ.get(ENV_KEY) or env.get(ENV_KEY) or ""
    sec = os.environ.get(ENV_SECRET) or env.get(ENV_SECRET) or ""
    key, sec = key.strip(), sec.strip()
    if not key or not sec or key.startswith("isi_") or sec.startswith("isi_"):
        return None
    return key, sec


def tanda_tangan(secret: str, query: str) -> str:
    """HMAC-SHA256 (hex) dari query string, sesuai dokumentasi Binance."""
    return hmac.new(secret.encode("utf-8"), query.encode("utf-8"), hashlib.sha256).hexdigest()


# ---------------------------------------------------------------- filter bursa
def _dec(x) -> Decimal:
    return Decimal(str(x))


def bulatkan_ke_bawah(nilai, step) -> Decimal:
    """Bulatkan nilai ke bawah ke kelipatan step (mis. LOT_SIZE stepSize)."""
    nilai, step = _dec(nilai), _dec(step)
    if step <= 0:
        return nilai
    return (nilai / step).to_integral_value(rounding=ROUND_DOWN) * step


def format_kuantitas(qty: Decimal, step) -> str:
    """Tulis kuantitas tanpa notasi ilmiah, dengan jumlah desimal sesuai step."""
    step = _dec(step).normalize()
    desimal = max(0, -step.as_tuple().exponent)
    return f"{qty:.{desimal}f}"


def ambil_filter(info_simbol: dict) -> dict:
    """Ringkas filter penting dari satu simbol exchangeInfo."""
    f = {x["filterType"]: x for x in info_simbol.get("filters", [])}
    lot = f.get("LOT_SIZE", {})
    notional = f.get("NOTIONAL") or f.get("MIN_NOTIONAL") or {}
    return {
        "step_size": _dec(lot.get("stepSize", "0")),
        "min_qty": _dec(lot.get("minQty", "0")),
        "max_qty": _dec(lot.get("maxQty", "0")) if lot.get("maxQty") else None,
        "min_notional": _dec(notional.get("minNotional", "0")),
        "base": info_simbol.get("baseAsset"), "quote": info_simbol.get("quoteAsset"),
        "status": info_simbol.get("status"),
    }


def siapkan_kuantitas(qty_mentah, harga, filt: dict) -> tuple[Decimal | None, str | None]:
    """Bulatkan kuantitas sesuai LOT_SIZE lalu cek minQty & NOTIONAL.
    Mengembalikan (kuantitas, None) bila valid, atau (None, alasan) bila ditolak."""
    qty = bulatkan_ke_bawah(qty_mentah, filt["step_size"])
    if filt["max_qty"] and qty > filt["max_qty"]:
        qty = bulatkan_ke_bawah(filt["max_qty"], filt["step_size"])
    if qty <= 0 or qty < filt["min_qty"]:
        return None, f"kuantitas {qty} di bawah minQty {filt['min_qty']}"
    nilai = qty * _dec(harga)
    if nilai < filt["min_notional"]:
        return None, f"nilai order {nilai:.4f} di bawah minNotional {filt['min_notional']}"
    return qty, None


# ---------------------------------------------------------------- client
class BinanceTestnetClient:
    """Client REST Spot Testnet. Alamat server dikunci; tidak bisa diganti dari luar."""

    def __init__(self, api_key: str | None = None, api_secret: str | None = None, timeout: int = 20):
        self._base = BASE_URL_TESTNET
        self._key = api_key
        self._secret = api_secret
        self._timeout = timeout
        self._selisih_waktu_ms = 0
        self._sesi = requests.Session()
        self._sesi.headers.update(HEADER)
        self._pastikan_testnet()

    @property
    def base_url(self) -> str:
        return self._base

    def _pastikan_testnet(self):
        if urlparse(self._base).hostname != HOST_DIIZINKAN or not self._base.startswith("https://"):
            raise ErrorBinance("Alamat server bukan Binance Spot Testnet. Dibatalkan demi keamanan.")

    @property
    def punya_kunci(self) -> bool:
        return bool(self._key and self._secret)

    # ----- inti permintaan
    def _minta(self, metode: str, path: str, params: dict | None = None, bertanda: bool = False):
        self._pastikan_testnet()
        params = dict(params or {})
        headers = {}
        if bertanda:
            if not self.punya_kunci:
                raise ErrorBinance("API key Testnet belum diisi. Isi file .env (lihat .env.example).")
            params["timestamp"] = int(time.time() * 1000) + self._selisih_waktu_ms
            params.setdefault("recvWindow", 10000)
            query = urlencode(params)
            query += "&signature=" + tanda_tangan(self._secret, query)
            headers["X-MBX-APIKEY"] = self._key
        else:
            query = urlencode(params)
        url = self._base + path + (("?" + query) if query else "")
        coba = 3 if metode == "GET" else 1
        err = None
        for i in range(coba):
            try:
                r = self._sesi.request(metode, url, headers=headers, timeout=self._timeout, allow_redirects=False)
            except requests.RequestException as e:
                err = f"koneksi gagal ({type(e).__name__})"
                time.sleep(1.5 * (i + 1))
                continue
            if 300 <= r.status_code < 400:
                raise ErrorBinance("Server mencoba mengalihkan ke alamat lain; ditolak demi keamanan.")
            try:
                data = r.json()
            except ValueError:
                data = None
            if r.status_code == 200:
                return data
            if isinstance(data, dict) and "code" in data:
                raise ErrorBinance(f"Binance Testnet menolak {path}: kode {data['code']} - {data.get('msg')}")
            err = f"HTTP {r.status_code}"
            if r.status_code < 500:
                break
            time.sleep(1.5 * (i + 1))
        raise ErrorBinance(f"Gagal memanggil {path}: {err}. Periksa internet lalu coba lagi.")

    # ----- endpoint publik
    def ping(self):
        return self._minta("GET", "/api/v3/ping")

    def time(self) -> int:
        return int(self._minta("GET", "/api/v3/time")["serverTime"])

    def sinkron_waktu(self) -> int:
        """Hitung selisih jam PC dengan server agar tanda tangan tidak ditolak (-1021)."""
        lokal = int(time.time() * 1000)
        self._selisih_waktu_ms = self.time() - lokal
        return self._selisih_waktu_ms

    def exchange_info(self, simbol: str) -> dict:
        d = self._minta("GET", "/api/v3/exchangeInfo", {"symbol": simbol.upper()})
        if not d.get("symbols"):
            raise ErrorBinance(f"Pasangan {simbol} tidak ada di Binance Testnet.")
        return d["symbols"][0]

    def ticker_price(self, simbol: str) -> float:
        return float(self._minta("GET", "/api/v3/ticker/price", {"symbol": simbol.upper()})["price"])

    # ----- endpoint bertanda tangan
    def account(self) -> dict:
        return self._minta("GET", "/api/v3/account", bertanda=True)

    def saldo_bebas(self, aset: str) -> Decimal:
        for b in self.account().get("balances", []):
            if b["asset"] == aset.upper():
                return _dec(b["free"])
        return Decimal("0")

    def order_market(self, simbol: str, sisi: str, kuantitas: str, uji: bool = False) -> dict:
        """Order MARKET (BUY/SELL) di Testnet. uji=True memakai /order/test (hanya validasi)."""
        sisi = sisi.upper()
        if sisi not in ("BUY", "SELL"):
            raise ErrorBinance("Sisi order harus BUY atau SELL.")
        params = {"symbol": simbol.upper(), "side": sisi, "type": "MARKET",
                  "quantity": kuantitas, "newOrderRespType": "FULL"}
        return self._minta("POST", "/api/v3/order/test" if uji else "/api/v3/order", params, bertanda=True)

    def open_orders(self, simbol: str | None = None) -> list:
        return self._minta("GET", "/api/v3/openOrders", {"symbol": simbol.upper()} if simbol else None, bertanda=True)

    def my_trades(self, simbol: str, limit: int = 50) -> list:
        return self._minta("GET", "/api/v3/myTrades", {"symbol": simbol.upper(), "limit": limit}, bertanda=True)
