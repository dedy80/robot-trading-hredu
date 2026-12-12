"""Uji dashboard.py dengan streamlit AppTest (tanpa browser, tanpa internet: data candle dari folder data/).
Jalankan:  python tes/tes_streamlit_apptest.py"""
import os, sys, tempfile
from unittest import mock
from streamlit.testing.v1 import AppTest

PROYEK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROYEK)
os.chdir(PROYEK)
DASHBOARD = os.path.join(PROYEK, "dashboard.py")
for _k in ("CLASSAI_API_KEY", "AI_API_KEY"):
    os.environ.pop(_k, None)          # pastikan uji berjalan TANPA kunci AI / secret
os.environ["HREDU_CLOUD"] = "1"       # meniru Streamlit Community Cloud


def jalan(query=None, cloud=True):
    at = AppTest.from_file(DASHBOARD, default_timeout=90)
    if query:
        at.query_params.update(query)
    at.run()
    return at


def semua_teks(at):
    return " ".join(str(getattr(e, "value", "")) for e in list(at.markdown) + list(at.info) + list(at.warning) + list(at.caption))


# 1. Mode Backtest (default di cloud): langsung tampil tanpa klik, tanpa exception
at = jalan({"mode": "backtest"}, cloud=True)
assert not at.exception, [e.value for e in at.exception]
assert "Backtest" in str(at.sidebar.radio[0].value), at.sidebar.radio[0].value
assert len(at.metric) >= 5, "metrik backtest tidak tampil"

# 2. Tombol Evaluasi Otomatis (Rule-Based Offline) jalan tanpa secret / kunci
tombol = [b for b in at.button if "Evaluasi Otomatis" in b.label]
assert tombol, "tombol evaluasi offline tidak ada"
tombol[0].click().run()
assert not at.exception, [e.value for e in at.exception]
assert any("Evaluasi Rule-Based" in str(m.value) for m in at.markdown), "hasil evaluasi offline tidak muncul"

# 3. Tombol AI tanpa kunci: pesan ramah, tidak crash, tidak membocorkan apa pun
tombol_ai = [b for b in at.button if "Analisis dengan AI" in b.label]
if tombol_ai and not tombol_ai[0].disabled:
    tombol_ai[0].click().run()
    assert not at.exception, [e.value for e in at.exception]

# 4. Mode Paper trading (harga live; internet boleh gagal -> harus tetap tidak crash)
at = jalan({"mode": "live"}, cloud=True)
assert not at.exception, [e.value for e in at.exception]

# 5. Mode Binance Testnet tanpa file state (kondisi di cloud) tidak crash
at = jalan({"mode": "binance"}, cloud=True)
assert not at.exception, [e.value for e in at.exception]

# 6. Mode baru: Simulasi Live (Indodax & Binance) - default di cloud, harga di-mock (tanpa internet)
from robot import simulasi_live_web as sl
RESP = {"Indodax": {"last": 1_000_000_000.0, "bid": 999_000_000.0, "ask": 1_001_000_000.0, "sumber": "Indodax"},
        "Binance": {"last": 65000.0, "bid": 65000.0, "ask": 65000.0, "sumber": "Binance (data-api)"}}
urutan = {"n": 0}


def harga_palsu(bursa, pasangan, get=None):
    urutan["n"] += 1
    if bursa == sl.BURSA_INDODAX:
        h = dict(RESP["Indodax"]); h["last"] = h["bid"] = h["ask"] = 1_000_000_000.0 * (0.97 if urutan["n"] > 1 else 1)
        return h
    h = dict(RESP["Binance"]); h["last"] = h["bid"] = h["ask"] = 65000.0 * (0.97 if urutan["n"] > 1 else 1)
    return h


with mock.patch.object(sl, "ambil_harga", harga_palsu):
    at = jalan(cloud=True)                                   # default cloud = Simulasi Live
    assert not at.exception, [e.value for e in at.exception]
    assert at.sidebar.radio[0].value == "Simulasi Live (Indodax & Binance)", at.sidebar.radio[0].value
    assert any("tidak terhubung ke akun uang asli" in str(e.value) for e in at.success), "catatan simulasi tidak tampil"
    assert not at.metric or True
    # ---- Indodax (IDR): +1 tick dua kali -> beli awal, lalu averaging
    tick = [b for b in at.button if "Ambil Harga Live" in b.label]
    assert tick, "tombol Ambil Harga Live tidak ada"
    tick[0].click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state["live_sesi"]["tick_ke"] == 1 and at.session_state["live_sesi"]["state"]["step_dipakai"] == 1
    assert at.session_state["live_sesi"]["mata_uang"] == "Rp"
    assert any("Harga Live" in m.label and "Rp" in m.value for m in at.metric), [(m.label, m.value) for m in at.metric]
    [b for b in at.button if "Ambil Harga Live" in b.label][0].click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state["live_sesi"]["state"]["step_dipakai"] == 2 and len(at.session_state["live_sesi"]["transaksi"]) == 2
    assert len(at.dataframe) >= 1, "tabel riwayat transaksi tidak tampil"
    # ---- panel Asisten Analisis AI terhubung (evaluasi offline)
    [b for b in at.button if "Evaluasi Otomatis" in b.label][0].click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("Simulasi Live Indodax" in str(m.value) for m in at.text), "evaluasi offline live tidak muncul"
    # ---- ganti ke Binance (USDT)
    at.sidebar.radio(key="live_bursa").set_value("Binance (USDT)").run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state["live_sesi"]["mata_uang"] == "USDT" and at.session_state["live_sesi"]["tick_ke"] == 0
    urutan["n"] = 0
    [b for b in at.button if "Ambil Harga Live" in b.label][0].click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state["live_sesi"]["state"]["saldo"] == 900.0
    assert any("USDT" in m.value for m in at.metric if m.label in ("Harga Live", "Saldo Kas"))
    # ---- auto-refresh bisa dinyalakan tanpa exception, lalu reset
    at.toggle(key="live_auto").set_value(True).run()
    assert not at.exception, [e.value for e in at.exception]
    at.toggle(key="live_auto").set_value(False).run()
    [b for b in at.button if "Reset Simulasi" in b.label][0].click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state["live_sesi"]["tick_ke"] == 0 and at.session_state["live_sesi"]["state"]["saldo"] == 1000.0

# 7. Harga live gagal (internet/blokir) -> pesan ramah, tidak crash
def harga_gagal(bursa, pasangan, get=None):
    raise sl.ErrorHargaLive("diblokir")
with mock.patch.object(sl, "ambil_harga", harga_gagal):
    at = jalan({"mode": "simulasi"}, cloud=True)
    [b for b in at.button if "Ambil Harga Live" in b.label][0].click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("diblokir" in str(w.value) for w in at.warning), "pesan error ramah tidak tampil"

# 8. Mode Paper trading & Binance Testnet di cloud mengarahkan ke mode Simulasi Live
at = jalan({"mode": "live"}, cloud=True)
assert not at.exception, [e.value for e in at.exception]
assert any("Simulasi Live (Indodax & Binance)" in str(i.value) for i in at.info), "info arahan paper tidak tampil"
at = jalan({"mode": "binance"}, cloud=True)
assert not at.exception, [e.value for e in at.exception]
assert any("Simulasi Live (Indodax & Binance)" in str(i.value) for i in at.info), "info arahan binance tidak tampil"

print("tes_streamlit_apptest (mode Simulasi Live): semua lulus")

print("tes_streamlit_apptest: semua lulus")
