"""Uji otomatis ASISTEN ANALISIS AI & evaluasi rule-based (tanpa internet, tanpa API key asli).
Jalankan:  python tes/tes_analisis_ai.py"""
import os, sys, tempfile, inspect
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import requests
from robot import analisis_ai as A
from robot.konfigurasi import muat_parameter_ai, ParameterAI, Parameter, ParameterBinance

KUNCI_PALSU = "sk-TESTPALSU1234567890abcdef"


def dasar(**ubah):
    r = {"mode": "Backtest", "pasangan": "BTCIDR", "mata_uang": "Rp", "saldo_awal": 10_000_000,
         "untung_rugi": 500_000, "untung_rugi_persen": 5.0, "perubahan_harga_persen": 12.0,
         "jumlah_transaksi": 40, "siklus_tp": 12, "siklus_sl": 0, "total_fee": 60_000,
         "maks_drawdown_persen": 6.5, "step_tertinggi": 3, "step_maks": 6, "posisi_terbuka": False,
         "jarak_step_persen": 2.0, "take_profit_persen": 1.5, "stop_loss_persen": 8.0,
         "fee_beli_persen": 0.2111, "fee_jual_persen": 0.4211, "pengali_ukuran": 1.0,
         "modal_maksimal": 3_000_000}
    r.update(ubah)
    return r


def respons(status=200, isi=None):
    m = mock.Mock()
    m.status_code = status
    m.json.return_value = isi if isi is not None else {"choices": [{"message": {"content": "1. Ringkasan Performa\nBagus."}}]}
    return m


# ---------------------------------------------------------------- evaluator offline
t = A.analisis_offline_rule_based(dasar())
assert "UNTUNG" in t and "RINGKASAN PERFORMA" in t and "EVALUASI ATURAN" in t and "CATATAN RISIKO" in t
assert "rule-based" in t and "bukan sinyal pasti" in t.lower() and "jaminan profit" in t.lower()
assert "1 : 5.3" in t            # rasio TP:SL = 8 / 1.5
assert "Untung tanpa stop loss" in t   # pelajaran: untung belum tentu aman

t = A.analisis_offline_rule_based(dasar(untung_rugi=-800_000, untung_rugi_persen=-8, siklus_tp=1, siklus_sl=4))
assert "RUGI" in t and "Banyak stop loss" in t and "tren" in t.lower()
assert "20%" in t                  # 1 dari 5 siklus take profit

t = A.analisis_offline_rule_based(dasar(jumlah_transaksi=0, siklus_tp=0, siklus_sl=0, untung_rugi=0, untung_rugi_persen=0, total_fee=0))
assert "Belum ada transaksi" in t and "UNTUNG" not in t and "RUGI" not in t

t = A.analisis_offline_rule_based(dasar(take_profit_persen=0.5))     # TP < total fee (0,6322%)
assert "PERINGATAN" in t and "tidak lebih besar dari total fee" in t

t = A.analisis_offline_rule_based(dasar(jarak_step_persen=10.0, stop_loss_persen=8.0))
assert "lebih lebar dari stop loss" in t
t = A.analisis_offline_rule_based(dasar(jarak_step_persen=1.0, take_profit_persen=1.5))
assert "lebih kecil dari take profit" in t
t = A.analisis_offline_rule_based(dasar(step_tertinggi=6, step_maks=6, posisi_terbuka=True))
assert "Seluruh step habis terpakai" in t and "posisi terbuka" in t.lower()
t = A.analisis_offline_rule_based(dasar(pengali_ukuran=1.5))
assert "martingale" in t
# data minim / kosong tidak boleh error
assert "RINGKASAN PERFORMA" in A.analisis_offline_rule_based({})
assert "RINGKASAN PERFORMA" in A.analisis_offline_rule_based({"untung_rugi": "bukan angka", "aneh": object()})
# offline tidak menyentuh jaringan
with mock.patch.object(requests, "post", side_effect=AssertionError("tidak boleh ada internet")):
    A.analisis_offline_rule_based(dasar())

# ---------------------------------------------------------------- sanitasi prompt
kotor = dasar(api_key=KUNCI_PALSU, secret="rahasiaBESAR", CLASSAI_API_KEY=KUNCI_PALSU,
              pasangan="BTC api_key=" + KUNCI_PALSU, catatan="Bearer abcdefghijklmnop")
bersih = A.bersihkan_ringkasan(kotor)
assert "api_key" not in bersih and "secret" not in bersih and "CLASSAI_API_KEY" not in bersih and "catatan" not in bersih
prompt = A.susun_prompt_pengguna(kotor)
for rahasia in (KUNCI_PALSU, "rahasiaBESAR", "abcdefghijklmnop"):
    assert rahasia not in prompt, rahasia
    assert rahasia not in A.analisis_offline_rule_based(kotor)
assert "untung_rugi" in prompt and "jarak_step_persen" in prompt
assert "TESTPALSU" not in A.bersihkan_teks("kunci " + KUNCI_PALSU)
assert "Rahasia123456" not in A.bersihkan_teks("x Rahasia123456 y", rahasia_tambahan=("Rahasia123456",))

# ringkasan dari modul robot (adapter) memakai daftar putih
p = Parameter()
h = {"saldo_awal": 1e7, "untung_rugi": 1e5, "untung_rugi_persen": 1.0, "jumlah_transaksi": 4, "siklus_tp": 1, "siklus_sl": 0,
     "total_fee": 5000, "maks_drawdown_persen": 2.0, "step_tertinggi": 2, "posisi_terbuka": False,
     "periode_awal": "2026-01-01 00:00", "periode_akhir": "2026-02-01 00:00"}
rb = A.ringkasan_dari_backtest(h, p)
assert rb["mode"] == "Backtest" and rb["step_maks"] == p.maks_step_tambahan + 1 and rb["take_profit_persen"] == p.take_profit_persen
pb = ParameterBinance()
rbn = A.ringkasan_dari_binance({"untung_rugi_terealisasi": 1.5, "siklus_tp": 2, "siklus_sl": 0, "koin": 0.0,
                                "modal_posisi": 0.0, "step_dipakai": 0, "total_fee_usdt": 0.2}, pb, 6)
assert rbn["mata_uang"] == "USDT" and rbn["jumlah_transaksi"] == 6 and abs(rbn["untung_rugi"] - 1.5) < 1e-9
assert "USDT" in A.analisis_offline_rule_based(rbn)
rpp = A.ringkasan_dari_paper({"untung_rugi": 0, "untung_rugi_persen": 0, "siklus_tp": 0, "siklus_sl": 0, "total_fee": 0,
                              "maks_drawdown_persen": 0, "step_dipakai": 0, "step_maks": 6, "koin": 0.0}, p, 0)
assert rpp["mode"] == "Paper trading"

# ---------------------------------------------------------------- klien AI (mock)
with mock.patch.object(requests, "post", return_value=respons()) as m:
    t = A.analisis_dengan_ai(dasar(), "https://router.classai.id/v1/", "deepseek-v4.1-flash", KUNCI_PALSU)
    args, kw = m.call_args
    assert args[0] == "https://router.classai.id/v1/chat/completions"
    assert kw["json"]["model"] == "deepseek-v4.1-flash" and kw["timeout"] == 30
    assert kw["headers"]["Authorization"] == "Bearer " + KUNCI_PALSU
    sistem = kw["json"]["messages"][0]["content"]
    for kata in ("Bahasa Indonesia", "Ringkasan Performa", "Evaluasi Aturan Rule-Based", "Pelajaran & Catatan Risiko",
                 "bukan sinyal pasti", "bukan jaminan profit"):
        assert kata in sistem, kata
    assert KUNCI_PALSU not in str(kw["json"])          # kunci hanya di header, tidak di isi prompt
    assert "Ringkasan Performa" in t and "bukan sinyal pasti" in t.lower()   # pengingat ditambahkan otomatis
    assert KUNCI_PALSU not in t

# jawaban AI yang membocorkan kunci harus disamarkan
bocor = respons(isi={"choices": [{"message": {"content": "Kunci Anda " + KUNCI_PALSU + " bukan sinyal pasti dan bukan jaminan."}}]})
with mock.patch.object(requests, "post", return_value=bocor):
    assert KUNCI_PALSU not in A.analisis_dengan_ai(dasar(), "https://x/v1", "m", KUNCI_PALSU)

for kode, potongan in ((402, "Kredit AI habis"), (401, "tidak valid"), (403, "tidak valid"), (429, "membatasi"),
                       (404, "tidak ditemukan"), (500, "bermasalah")):
    with mock.patch.object(requests, "post", return_value=respons(status=kode, isi={"error": {"message": "kunci " + KUNCI_PALSU}})):
        t = A.analisis_dengan_ai(dasar(), "https://x/v1", "m", KUNCI_PALSU)
    assert potongan in t, (kode, t)
    assert "Offline Rule-Based" in t and KUNCI_PALSU not in t, (kode, t)

with mock.patch.object(requests, "post", side_effect=requests.exceptions.Timeout("timeout " + KUNCI_PALSU)):
    t = A.analisis_dengan_ai(dasar(), "https://x/v1", "m", KUNCI_PALSU, timeout=1)
assert "tepat waktu" in t and KUNCI_PALSU not in t
with mock.patch.object(requests, "post", side_effect=requests.exceptions.ConnectionError("gagal " + KUNCI_PALSU)):
    t = A.analisis_dengan_ai(dasar(), "https://x/v1", "m", KUNCI_PALSU)
assert "Tidak bisa terhubung" in t and KUNCI_PALSU not in t
with mock.patch.object(requests, "post", return_value=respons(isi={"aneh": 1})):
    assert "tidak dapat dibaca" in A.analisis_dengan_ai(dasar(), "https://x/v1", "m", KUNCI_PALSU)
# tanpa kunci: tidak boleh memanggil internet
with mock.patch.object(requests, "post", side_effect=AssertionError("tidak boleh dipanggil")):
    for kosong in ("", "   ", None):
        assert "API key belum diisi" in A.analisis_dengan_ai(dasar(), "https://x/v1", "m", kosong)

# ---------------------------------------------------------------- muat_kunci_ai
def tulis_env(isi):
    d = tempfile.mkdtemp()
    f = os.path.join(d, ".env")
    with open(f, "w", encoding="utf-8") as fh:
        fh.write(isi)
    return f

bersihkan_env = {k: v for k, v in os.environ.items() if k not in (A.ENV_KUNCI_UTAMA, A.ENV_KUNCI_CADANGAN)}
with mock.patch.dict(os.environ, bersihkan_env, clear=True):
    assert A.muat_kunci_ai(tulis_env("CLASSAI_API_KEY=" + KUNCI_PALSU + "\n")) == KUNCI_PALSU
    assert A.muat_kunci_ai(tulis_env("# komentar\nAI_API_KEY='" + KUNCI_PALSU + "'\n")) == KUNCI_PALSU      # cadangan + kutip
    assert A.muat_kunci_ai(tulis_env("CLASSAI_API_KEY=utama\nAI_API_KEY=cadangan\n")) == "utama"
    assert A.muat_kunci_ai(tulis_env("CLASSAI_API_KEY=\n")) is None
    assert A.muat_kunci_ai(tulis_env("CLASSAI_API_KEY=isi_di_sini\n")) is None
    assert A.muat_kunci_ai(tulis_env("BINANCE_TESTNET_API_KEY=abc\n")) is None      # kunci lain tidak ikut terbaca
    assert A.muat_kunci_ai(os.path.join(tempfile.mkdtemp(), "tidak_ada.env")) is None
    assert A.ada_kunci_ai(tulis_env("CLASSAI_API_KEY=" + KUNCI_PALSU)) is True
    assert A.ada_kunci_ai(tulis_env("")) is False
    f = tulis_env("CLASSAI_API_KEY=dariFile\n")
    with mock.patch.dict(os.environ, {"CLASSAI_API_KEY": "dariEnv"}):
        assert A.muat_kunci_ai(f) == "dariEnv"                  # environment diprioritaskan
    with mock.patch.dict(os.environ, {"AI_API_KEY": "cadanganEnv"}):
        assert A.muat_kunci_ai(tulis_env("")) == "cadanganEnv"
    # .env hanya dibaca, tidak berubah
    f = tulis_env("CLASSAI_API_KEY=" + KUNCI_PALSU + "\n")
    sebelum = open(f, "rb").read(); A.muat_kunci_ai(f); A.ada_kunci_ai(f)
    assert open(f, "rb").read() == sebelum

# ---------------------------------------------------------------- st.secrets (Streamlit Cloud): environ -> .env -> secrets
import streamlit as _st
with mock.patch.dict(os.environ, bersihkan_env, clear=True):
    with mock.patch.object(_st, "secrets", {"CLASSAI_API_KEY": "dariSecrets"}):
        assert A.muat_kunci_ai(tulis_env("")) == "dariSecrets"                              # hanya secrets
        assert A.muat_kunci_ai(tulis_env("CLASSAI_API_KEY=dariFile\n")) == "dariFile"       # .env lebih tinggi dari secrets
        with mock.patch.dict(os.environ, {"CLASSAI_API_KEY": "dariEnv"}):
            assert A.muat_kunci_ai(tulis_env("CLASSAI_API_KEY=dariFile\n")) == "dariEnv"    # environ paling tinggi
        assert A.muat_kunci_ai(tulis_env(""), pakai_secrets=False) is None
        assert A.ada_kunci_ai(tulis_env("")) is True
    with mock.patch.object(_st, "secrets", {"AI_API_KEY": "cadanganSecrets"}):
        assert A.muat_kunci_ai(tulis_env("")) == "cadanganSecrets"
    with mock.patch.object(_st, "secrets", {"CLASSAI_API_KEY": "isi_di_menu_secrets"}):
        assert A.muat_kunci_ai(tulis_env("")) is None                                       # teks contoh diabaikan
    class _Rusak:
        def get(self, *_):
            raise RuntimeError("tidak ada secrets.toml")
    with mock.patch.object(_st, "secrets", _Rusak()):
        assert A.muat_kunci_ai(tulis_env("")) is None                                       # error secrets tidak membuat crash
    assert A.muat_kunci_ai(tulis_env("")) is None                                           # di luar Streamlit / tanpa secrets.toml

# ---------------------------------------------------------------- konfigurasi [asisten_ai]
d = muat_parameter_ai()
assert d.base_url == "https://router.classai.id/v1" and d.model == "deepseek-v4.1-flash" and d.aktif is True
assert "deepseek-v4.1-flash" in A.MODEL_PILIHAN and set(A.MODEL_PILIHAN) >= {"minimax-m3", "claude-haiku-5.5", "claude-sonnet-5.5", "kai-baik"}
def cfg(isi):
    d = tempfile.mkdtemp(); f = os.path.join(d, "c.ini")
    open(f, "w", encoding="utf-8").write(isi); return f
p = muat_parameter_ai(cfg("[asisten_ai]\nbase_url = https://contoh.id/v1/\nmodel = kai-baik\naktif = false\n"))
assert p.base_url == "https://contoh.id/v1" and p.model == "kai-baik" and p.aktif is False
assert muat_parameter_ai(cfg("[umum]\npasangan = btcidr\n")) == ParameterAI()          # bagian tak ada -> bawaan
try:
    muat_parameter_ai(cfg("[asisten_ai]\naktif = mungkin\n")); raise SystemExit("seharusnya error")
except ValueError as e:
    assert "aktif" in str(e)

# ---------------------------------------------------------------- jaminan: modul AI tidak bisa memasang order / menulis .env
import ast
pohon = ast.parse(inspect.getsource(A))
impor = set()
for n in ast.walk(pohon):
    if isinstance(n, ast.Import):
        impor |= {a.name for a in n.names}
    elif isinstance(n, ast.ImportFrom):
        impor.add(n.module or "")
assert impor <= {"__future__", "os", "re", "requests", "streamlit"}, impor          # tidak mengimpor modul eksekusi order / strategi
for n in ast.walk(pohon):
    if isinstance(n, ast.Call):
        nama = getattr(n.func, "id", getattr(n.func, "attr", ""))
        assert nama not in ("remove", "rename", "unlink", "system", "popen", "write", "writelines"), nama
        if nama == "open":          # open() hanya boleh membaca
            mode = [a.value for a in n.args[1:2] if isinstance(a, ast.Constant)] + \
                   [k.value.value for k in n.keywords if k.arg == "mode"]
            assert all(m in ("r", "rb") for m in mode) and "w" not in str(mode) and "a" not in str(mode), mode

print("tes_analisis_ai: semua lulus")
