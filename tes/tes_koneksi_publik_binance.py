"""Cek koneksi PUBLIK ke Binance Spot Testnet (tanpa API key, tanpa order). Butuh internet.
Jalankan:  python tes/tes_koneksi_publik_binance.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot.binance_testnet import BinanceTestnetClient, ambil_filter

c = BinanceTestnetClient()
assert c.ping() == {}
print("ping OK  ->", c.base_url + "/api/v3/ping")
h = c.ticker_price("BTCUSDT"); assert h > 0
print(f"ticker/price BTCUSDT OK -> {h:,.2f} USDT")
f = ambil_filter(c.exchange_info("BTCUSDT")); assert f["step_size"] > 0 and f["min_notional"] > 0
print("exchangeInfo OK -> stepSize", f["step_size"], "minNotional", f["min_notional"])
print("KONEKSI PUBLIK BINANCE TESTNET OK")
