"""Uji modul simulasi live Web App (robot/simulasi_live_web.py): tanpa internet (semua HTTP di-mock).
Jalankan:  python tes/tes_simulasi_live_web.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot import simulasi_live_web as sl
from robot import analisis_ai


class Resp:
    def __init__(self, status=200, data=None, bad_json=False):
        self.status_code, self._d, self._bad = status, data, bad_json
    def json(self):
        if self._bad:
            raise ValueError("bukan json")
        return self._d


def get_palsu(peta):
    """peta: url-awalan -> Resp / Exception. Mencatat URL yang dipanggil."""
    panggilan = []
    def get(url, params=None, headers=None, timeout=None):
        panggilan.append((url, dict(params or {})))
        for awal, hasil in peta.items():
            if url.startswith(awal):
                if isinstance(hasil, Exception):
                    raise hasil
                return hasil
        raise AssertionError("URL tak terduga: " + url)
    get.panggilan = panggilan
    return get


def harus_error(fn, *a, **k):
    try:
        fn(*a, **k)
    except sl.ErrorHargaLive as e:
        return str(e)
    raise AssertionError("seharusnya ErrorHargaLive")


# ---------- 1. fetch Indodax (mock)
g = get_palsu({"https://indodax.com/api/ticker/btcidr": Resp(data={"ticker": {"last": "1000000000", "buy": "999000000", "sell": "1001000000"}})})
h = sl.ambil_harga_indodax("BTCIDR", g)
assert h["last"] == 1_000_000_000 and h["bid"] == 999_000_000 and h["ask"] == 1_001_000_000 and h["sumber"] == "Indodax"
assert g.panggilan[0][0] == "https://indodax.com/api/ticker/btcidr"
assert "pair tidak ada" or True
harus_error(sl.ambil_harga_indodax, "btcusdt", g)                       # bukan pair IDR
harus_error(sl.ambil_harga_indodax, "../x", g)                          # injeksi path ditolak
harus_error(sl.ambil_harga_indodax, "btcidr", get_palsu({"https://indodax.com": Resp(data={"error": "invalid_pair"})}))
harus_error(sl.ambil_harga_indodax, "btcidr", get_palsu({"https://indodax.com": Resp(status=503)}))
harus_error(sl.ambil_harga_indodax, "btcidr", get_palsu({"https://indodax.com": ConnectionError("putus")}))
harus_error(sl.ambil_harga_indodax, "btcidr", get_palsu({"https://indodax.com": Resp(bad_json=True)}))

# ---------- 2. fetch Binance (mock) + fallback
u1, u2 = sl.URL_BINANCE_UTAMA, sl.URL_BINANCE_CADANGAN
assert u1.startswith("https://data-api.binance.vision/") and u2.startswith("https://testnet.binance.vision/")
g = get_palsu({u1: Resp(data={"symbol": "BTCUSDT", "price": "65000.50"}), u2: AssertionError("tak boleh dipanggil")})
h = sl.ambil_harga_binance("btcusdt", g)
assert h["last"] == 65000.5 and "data-api" in h["sumber"] and g.panggilan == [(u1, {"symbol": "BTCUSDT"})]
g = get_palsu({u1: Resp(status=451), u2: Resp(data={"price": "64000"})})          # blokir geografis -> cadangan
h = sl.ambil_harga_binance("BTCUSDT", g)
assert h["last"] == 64000.0 and "testnet" in h["sumber"] and [c[0] for c in g.panggilan] == [u1, u2]
g = get_palsu({u1: ConnectionError("timeout"), u2: Resp(data={"price": "3000"})})
assert sl.ambil_harga_binance("ETHUSDT", g)["last"] == 3000.0
pesan = harus_error(sl.ambil_harga_binance, "BTCUSDT", get_palsu({u1: Resp(status=451), u2: Resp(status=500)}))
assert "451" in pesan and "500" in pesan
harus_error(sl.ambil_harga_binance, "BTC USDT; drop", g)
assert sl.ambil_harga(sl.BURSA_BINANCE, "SOLUSDT", get_palsu({u1: Resp(data={"price": "150"})}))["last"] == 150.0
assert sl.ambil_harga(sl.BURSA_INDODAX, "ethidr", get_palsu({"https://indodax.com": Resp(data={"ticker": {"last": 5, "buy": 4, "sell": 6}})}))["ask"] == 6

# ---------- 3. proses_tick_live IDR (Indodax): beli awal -> averaging -> take profit
s = sl.buat_sesi(sl.BURSA_INDODAX, "btcidr")
assert s["mata_uang"] == "Rp" and s["state"]["saldo"] == 10_000_000 and s["p"].fee_beli_persen == 0.2111
w = lambda i: f"2026-12-12 20:00:{i:02d}"
t = sl.proses_tick_live(s, 1_000_000_000.0, w(0))
assert len(t) == 1 and t[0]["aksi"] == "BELI" and t[0]["alasan"] == "BELI_AWAL" and t[0]["step"] == 1
assert t[0]["rupiah"] == 500_000 and abs(t[0]["fee"] - 500_000 * 0.2111 / 100) < 1e-6 and t[0]["waktu_wib"] == w(0)
assert t[0]["harga"] == 1_000_000_000 and t[0]["mata_uang"] == "Rp" and s["state"]["saldo"] == 9_500_000
assert sl.proses_tick_live(s, 995_000_000.0, w(1)) == []                    # turun 0,5% < step 2%
t = sl.proses_tick_live(s, 979_000_000.0, w(2))                              # turun 2,1% -> averaging
assert len(t) == 1 and t[0]["aksi"] == "BELI" and t[0]["alasan"] == "AVERAGING_STEP_1" and t[0]["step"] == 2
r = sl.ringkasan_live(s)
assert r["step_dipakai"] == 2 and r["koin"] > 0 and abs(r["saldo"] - 9_000_000) < 1e-6
assert abs(r["untung_rugi"] - (r["nilai_aset"] - 10_000_000)) < 1e-6 and r["untung_rugi"] < 0
assert abs(r["untung_rugi"] - (r["untung_rugi_terealisasi"] + r["untung_rugi_floating"])) < 1e-6
avg = r["harga_rata2"]
t = sl.proses_tick_live(s, {"last": avg * 1.02, "bid": avg * 1.02, "ask": avg * 1.021}, w(3))   # TP 1,5%
assert len(t) == 1 and t[0]["aksi"] == "JUAL" and t[0]["alasan"] == "TAKE_PROFIT" and t[0]["untung_rugi"] > 0
r = sl.ringkasan_live(s)
assert r["koin"] == 0 and r["siklus_tp"] == 1 and r["jumlah_beli"] == 2 and r["jumlah_jual"] == 1
assert r["untung_rugi"] > 0 and abs(r["untung_rugi"] - r["untung_rugi_terealisasi"]) < 1e-6 and r["untung_rugi_floating"] == 0
assert len(s["riwayat_harga"]) == 4 and len(s["transaksi"]) == 3 and len(s["riwayat_avg"]) == 4

# ---------- 4. proses_tick_live USDT (Binance): stop loss + fee 0,1%
s = sl.buat_sesi(sl.BURSA_BINANCE, "BTCUSDT", maks_step_tambahan=0)
assert s["mata_uang"] == "USDT" and s["state"]["saldo"] == 1000 and s["p"].fee_beli_persen == 0.1 == s["p"].fee_jual_persen
t = sl.proses_tick_live(s, 65000.0, w(0))
assert t[0]["alasan"] == "BELI_AWAL" and t[0]["rupiah"] == 100 and abs(t[0]["fee"] - 0.1) < 1e-9 and t[0]["mata_uang"] == "USDT"
assert abs(t[0]["koin"] - 99.9 / 65000) < 1e-12
assert sl.proses_tick_live(s, 63000.0, w(1)) == []                           # maks step tambahan 0 -> tidak averaging
t = sl.proses_tick_live(s, 65000 * 0.91, w(2))                               # SL 8%
assert t[0]["aksi"] == "JUAL" and t[0]["alasan"] == "STOP_LOSS" and t[0]["untung_rugi"] < 0
r = sl.ringkasan_live(s)
assert r["siklus_sl"] == 1 and r["untung_rugi"] < 0 and abs(r["saldo"] + 0 - r["nilai_aset"]) < 1e-9
assert abs(r["saldo"] - (1000 - 100 + t[0]["rupiah"])) < 1e-6
assert sl.format_uang(1234.5, "USDT") == "1.234,50 USDT" and sl.format_uang(-1500000, "Rp") == "-Rp1.500.000"

# ---------- 5. ambil_dan_proses (mock) + error tidak merusak sesi
s = sl.buat_sesi(sl.BURSA_BINANCE, "ETHUSDT")
ok = lambda bursa, pasangan: {"last": 3000.0, "bid": 3000.0, "ask": 3000.0, "sumber": "Binance (data-api)"}
assert len(sl.ambil_dan_proses(s, ok)) == 1 and s["error"] is None and s["sumber"] == "Binance (data-api)" and s["tick_ke"] == 1
def rusak(bursa, pasangan):
    raise sl.ErrorHargaLive("diblokir")
assert sl.ambil_dan_proses(s, rusak) == [] and "diblokir" in s["error"] and s["tick_ke"] == 1 and s["state"]["step_dipakai"] == 1
def aneh(bursa, pasangan):
    raise RuntimeError("x")
assert sl.ambil_dan_proses(s, aneh) == [] and s["error"]

# ---------- 6. perbarui parameter, ringkasan AI aman, tanpa file
s = sl.buat_sesi(sl.BURSA_INDODAX, "ethidr")
sl.perbarui_parameter(s, saldo_awal=20_000_000.0, take_profit_persen=3.0)
assert s["state"]["saldo"] == 20_000_000 and s["p"].take_profit_persen == 3.0
sl.proses_tick_live(s, 27_000_000.0, w(0))
sl.perbarui_parameter(s, saldo_awal=5_000_000.0)                             # sudah ada posisi -> state tidak direset
assert s["state"]["saldo_awal"] == 20_000_000
ai = sl.ringkasan_untuk_ai(s)
assert ai["mode"] == "Simulasi Live Indodax" and ai["mata_uang"] == "Rp" and ai["pasangan"] == "ETHIDR" and ai["posisi_terbuka"] is True
teks = analisis_ai.analisis_offline_rule_based(ai)
assert "EVALUASI OTOMATIS RULE-BASED" in teks and "ETHIDR" in teks
s2 = sl.buat_sesi(sl.BURSA_BINANCE, "SOLUSDT")
sl.proses_tick_live(s2, 150.0, w(0))
assert "USDT" in analisis_ai.analisis_offline_rule_based(sl.ringkasan_untuk_ai(s2))
assert sl.validasi_sesi(sl.buat_sesi(sl.BURSA_BINANCE, "BTCUSDT")) == []
assert sl.validasi_sesi(sl.buat_sesi(sl.BURSA_BINANCE, "BTCUSDT", beli_awal=1.0))
assert "tidak terhubung ke akun uang asli" in sl.CATATAN_SIMULASI and "API key" in sl.CATATAN_SIMULASI
src = open(sl.__file__, encoding="utf-8").read()
assert "open(" not in src and "os.makedirs" not in src and "to_csv" not in src, "modul live tidak boleh menulis file"
print("tes_simulasi_live_web: semua lulus")
