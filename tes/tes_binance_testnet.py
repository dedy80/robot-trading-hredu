"""Uji otomatis mode Binance Spot Testnet. TIDAK memakai API key dan TIDAK memasang order sungguhan
(order dijalankan pada klien palsu di memori).   Jalankan:  python tes/tes_binance_testnet.py"""
import os, sys, tempfile, json
from decimal import Decimal
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import robot.binance_testnet as BT
from robot.binance_testnet import (BinanceTestnetClient, ErrorBinance, tanda_tangan, bulatkan_ke_bawah,
                                   format_kuantitas, ambil_filter, siapkan_kuantitas, muat_kunci, baca_file_env)
from robot.binance_bot import RobotBinanceTestnet, rem_darurat_aktif, cek_batas_modal
from robot.konfigurasi import ParameterBinance

INFO_BTCUSDT = {"symbol": "BTCUSDT", "status": "TRADING", "baseAsset": "BTC", "quoteAsset": "USDT", "filters": [
    {"filterType": "LOT_SIZE", "minQty": "0.00001000", "maxQty": "9000.00000000", "stepSize": "0.00001000"},
    {"filterType": "NOTIONAL", "minNotional": "5.00000000", "applyMinToMarket": True}]}


class KlienPalsu:
    """Pengganti klien Binance di memori: mencatat order, tanpa internet."""
    def __init__(self, harga_list, usdt=1000.0):
        self.harga = list(harga_list); self.i = -1; self.usdt = usdt; self.btc = 0.0
        self.order = []; self.ticker_dipanggil = 0

    def exchange_info(self, s): return INFO_BTCUSDT
    def ticker_price(self, s):
        self.ticker_dipanggil += 1
        self.i = min(self.i + 1, len(self.harga) - 1); return self.harga[self.i]
    def saldo_bebas(self, aset): return Decimal(str(self.usdt if aset == "USDT" else self.btc))
    def order_market(self, simbol, sisi, kuantitas, uji=False):
        h = self.harga[self.i]; q = float(kuantitas); self.order.append((sisi, kuantitas))
        nilai = q * h
        if sisi == "BUY":
            self.usdt -= nilai; self.btc += q * 0.999
            fills = [{"price": str(h), "qty": kuantitas, "commission": str(q * 0.001), "commissionAsset": "BTC"}]
        else:
            self.btc -= q; self.usdt += nilai * 0.999
            fills = [{"price": str(h), "qty": kuantitas, "commission": str(nilai * 0.001), "commissionAsset": "USDT"}]
        return {"orderId": len(self.order), "executedQty": kuantitas, "cummulativeQuoteQty": str(nilai), "fills": fills}


def bot_uji(harga, **ubah):
    tmp = tempfile.mkdtemp()
    p = ParameterBinance(**{**dict(pasangan="BTCUSDT", beli_awal_usdt=25, jarak_step_persen=2, maks_step_tambahan=5,
                                   maks_modal_usdt=150, take_profit_persen=1.5, stop_loss_persen=8), **ubah})
    k = KlienPalsu(harga)
    b = RobotBinanceTestnet(k, p, file_state=os.path.join(tmp, "s.json"), file_log=os.path.join(tmp, "l.csv"),
                            file_stop=os.path.join(tmp, "STOP_ROBOT.txt"), cetak=lambda *_: None)
    return b, k, tmp


# 1. tanda tangan HMAC-SHA256 - contoh resmi dari dokumentasi Binance
sec = "NhqPtmdSJYdKjVHjA7PZj4Mge3R5YNiP1e3UZjInClVN65XAbvqqM6A7H5fATj0j"
q = "symbol=LTCBTC&side=BUY&type=LIMIT&timeInForce=GTC&quantity=1&price=0.1&recvWindow=5000&timestamp=1499827319559"
assert tanda_tangan(sec, q) == "c8db56825ae71d6d79447849e617115f4a920fa2acdcab2b053c4b2838bd6b71"
assert tanda_tangan("a", "b") != tanda_tangan("a", "c")

# 2. pembulatan LOT_SIZE
assert bulatkan_ke_bawah("0.123456789", "0.00001000") == Decimal("0.12345")
assert bulatkan_ke_bawah("0.000019", "0.00001") == Decimal("0.00001")
assert bulatkan_ke_bawah(Decimal("5.99"), "1") == Decimal("5")
assert format_kuantitas(Decimal("0.00054"), "0.00001000") == "0.00054"
assert format_kuantitas(Decimal("3"), "1.00000000") == "3"
f = ambil_filter(INFO_BTCUSDT)
qty, why = siapkan_kuantitas(0.000009, 46000, f); assert qty is None and "minQty" in why

# 3. NOTIONAL
qty, why = siapkan_kuantitas(0.00005, 46000, f); assert qty is None and "minNotional" in why   # 2.3 USDT < 5
qty, why = siapkan_kuantitas(25 / 46000, 46000, f); assert why is None and qty == Decimal("0.00054")  # 24.84 USDT
assert qty * 46000 >= f["min_notional"]
f_lama = ambil_filter({**INFO_BTCUSDT, "filters": [INFO_BTCUSDT["filters"][0], {"filterType": "MIN_NOTIONAL", "minNotional": "10"}]})
assert f_lama["min_notional"] == Decimal("10")      # dukung nama filter lama

# 4. penguncian URL Testnet
c = BinanceTestnetClient("k", "s")
assert c.base_url == "https://testnet.binance.vision" == BT.BASE_URL_TESTNET
os.environ["BINANCE_BASE_URL"] = "https://api.binance.com"; os.environ["BINANCE_BASE_URL_TESTNET"] = "https://api.binance.com"
assert BinanceTestnetClient("k", "s").base_url == "https://testnet.binance.vision"   # env tidak bisa menimpa
try:
    BinanceTestnetClient("k", "s", base_url="https://api.binance.com"); assert False
except TypeError:
    pass                                                                           # tidak ada parameter untuk ganti alamat
c._base = "https://api.binance.com"
try:
    c.ping(); assert False
except ErrorBinance as e:
    assert "bukan Binance Spot Testnet" in str(e)                                  # ditolak sebelum kirim apa pun
for host in ("https://testnet.binance.vision.evil.com", "http://testnet.binance.vision"):
    c._base = host
    try:
        c.ping(); assert False
    except ErrorBinance:
        pass
sumber = open(BT.__file__, encoding="utf-8").read()
assert sumber.count("https://api.binance.com") == 0 and sumber.count("https://api") == 0   # tidak ada alamat mainnet di kode klien

# 5. batas modal maksimal
assert cek_batas_modal(125, 25, 150) and not cek_batas_modal(126, 25, 150)
harga_turun = [100000 * (0.97 ** i) for i in range(12)]          # turun terus 3% per putaran, tanpa stop loss tercapai
b, k, _ = bot_uji(harga_turun, stop_loss_persen=90, maks_step_tambahan=10, maks_modal_usdt=100)
for _ in range(12):
    b.tick()
assert b.state["modal_posisi"] <= 100 + 1e-6, b.state["modal_posisi"]
assert len([o for o in k.order if o[0] == "BUY"]) <= 4            # 4 x 25 = 100 USDT, order ke-5 ditolak
assert b.state["catatan"].startswith("Beli DITOLAK: batas modal")

# 6. rem darurat STOP_ROBOT.txt
b, k, tmp = bot_uji([100000, 100000, 97000])
b.tick(); assert len(k.order) == 1                                  # tanpa rem: beli awal terjadi
open(os.path.join(tmp, "STOP_ROBOT.txt"), "w").write("stop")
assert rem_darurat_aktif(b.file_stop)
n_order, n_harga = len(k.order), k.ticker_dipanggil
assert b.tick() == [] and len(k.order) == n_order and k.ticker_dipanggil == n_harga   # tidak ada order, tidak ambil harga
assert "rem darurat" in b.state["status"]
b2, k2, tmp2 = bot_uji([100000, 100000])
open(os.path.join(tmp2, "STOP_ROBOT.txt"), "w").write("x")
assert b2.tick() == [] and k2.order == []

# 7. siklus penuh dengan klien palsu: beli awal -> averaging -> take profit; saldo & log konsisten
b, k, tmp = bot_uji([100000, 97900, 95900, 98500, 99700])
for _ in range(5):
    b.tick()
assert b.state["jumlah_beli"] == 3 and b.state["jumlah_jual"] == 1 and b.state["siklus_tp"] == 1, b.state
assert b.state["koin"] == 0 and b.state["untung_rugi_terealisasi"] > 0
assert all(float(q) % 0.00001 < 1e-12 or abs(float(q) / 0.00001 - round(float(q) / 0.00001)) < 1e-6 for _, q in k.order)
assert os.path.exists(b.file_log) and os.path.exists(b.file_state)

# 8. stop loss + jeda
b, k, _ = bot_uji([100000, 97900, 95900, 93900, 91900, 89900, 80000, 80000], maks_step_tambahan=2, stop_loss_persen=5)
for _ in range(8):
    b.tick()
assert b.state["siklus_sl"] == 1 and b.state["koin"] == 0
assert len([o for o in k.order if o[0] == "BUY"]) == 3              # jeda: tidak beli lagi setelah SL

# 9. rahasia tidak bocor ke state/log; pembacaan .env
os.environ.pop("BINANCE_TESTNET_API_KEY", None); os.environ.pop("BINANCE_TESTNET_API_SECRET", None)
tmpenv = os.path.join(tempfile.mkdtemp(), ".env")
open(tmpenv, "w").write("# komentar\nBINANCE_TESTNET_API_KEY=KUNCIUJI123\nBINANCE_TESTNET_API_SECRET='RAHASIAUJI456'\n")
assert muat_kunci(tmpenv) == ("KUNCIUJI123", "RAHASIAUJI456")
open(tmpenv, "w").write("BINANCE_TESTNET_API_KEY=isi_api_key_testnet_di_sini\nBINANCE_TESTNET_API_SECRET=isi_secret_testnet_di_sini\n")
assert muat_kunci(tmpenv) is None                                    # teks contoh dianggap belum diisi
b, k, tmp = bot_uji([100000, 100000]); b.tick()
for nama in os.listdir(tmp):
    isi = open(os.path.join(tmp, nama), encoding="utf-8").read()
    assert "RAHASIAUJI456" not in isi and "KUNCIUJI123" not in isi

# 10. validasi parameter
assert any("maks_modal_usdt" in w for w in ParameterBinance(maks_modal_usdt=0).validasi())
assert any("stop_loss" in w for w in ParameterBinance(stop_loss_persen=0).validasi())
assert ParameterBinance().validasi() == []
print("SEMUA UJI BINANCE TESTNET LULUS (10 kelompok uji)")
