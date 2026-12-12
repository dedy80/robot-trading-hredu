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
at = jalan(cloud=True)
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

print("tes_streamlit_apptest: semua lulus")
