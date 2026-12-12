"""DASHBOARD KELAS - tampilan lokal untuk peragaan (Streamlit).
Jalankan:  streamlit run dashboard.py     (atau klik 4_DASHBOARD.bat)
SIMULASI saja: tidak ada order sungguhan, tidak ada API key."""
import os
import tempfile
import time
import uuid

import pandas as pd
import streamlit as st

from robot.konfigurasi import muat_parameter, Parameter, muat_parameter_ai
from robot.indodax import ambil_candle, daftar_pasangan_idr, ErrorData
from robot.backtest import jalankan_backtest, teks_ringkasan, wib
from robot.grafik import grafik_backtest, grafik_live
from robot.paper import PaperTrader, wib_detik
from robot import strategi
from robot import analisis_ai
from robot import simulasi_live_web as lw

st.set_page_config(page_title="Robot Trading Simulasi HRedu", page_icon="📈", layout="wide")
st.markdown("<style>[data-testid='stMetricValue']{font-size:1.45rem}"
            "@media (max-width:640px){[data-testid='stMetricValue']{font-size:1.15rem}}</style>", unsafe_allow_html=True)

# Deteksi Streamlit Community Cloud (kode dijalankan dari /mount/src/...). Di cloud: mode awal = Backtest, dan
# file sementara per pengunjung ditaruh di folder temp (bukan di folder proyek bersama).
DI_CLOUD = os.path.abspath(__file__).replace("\\", "/").startswith("/mount/src") or os.environ.get("HREDU_CLOUD") == "1"
if "sesi_id" not in st.session_state:
    st.session_state.sesi_id = uuid.uuid4().hex[:10]
FOLDER_SEMENTARA = os.path.join(tempfile.gettempdir(), "hredu_robot_" + st.session_state.sesi_id)


def rp(x):
    return ("-" if x < 0 else "") + f"Rp{abs(x):,.0f}".replace(",", ".")


def pct(x, d=2):
    return f"{x:+.{d}f}%".replace(".", ",")


# ------------------------------------------------------------------ ASISTEN ANALISIS AI (hanya membaca hasil)
def panel_asisten_ai(ringkasan: dict, awalan: str):
    """Panel analisis: evaluasi offline (selalu jalan) + analisis AI (opsional). TIDAK pernah memasang order."""
    cfg_ai = muat_parameter_ai()
    with st.expander("🤖 Asisten Analisis AI & Evaluasi Rule-Based", expanded=False):
        st.info("Eksekusi robot tetap 100% berbasis aturan (rule-based). AI hanya membantu membaca hasil & memberi "
                "evaluasi belajar, tidak pernah memasang order.")
        kunci_hasil = f"{awalan}_hasil_ai"
        opsi = list(analisis_ai.MODEL_PILIHAN)
        if cfg_ai.model not in opsi:
            opsi.insert(0, cfg_ai.model)
        model = st.selectbox("Model AI (pilihan cepat)", opsi, index=opsi.index(cfg_ai.model), key=f"{awalan}_model_ai",
                             disabled=not cfg_ai.aktif,
                             help="Bawaan diatur di config.ini bagian [asisten_ai]. Model lain memakai lebih banyak kredit.")
        b1, b2 = st.columns(2)
        klik_offline = b1.button("🧮 Evaluasi Otomatis (Rule-Based Offline)", width="stretch", key=f"{awalan}_btn_off")
        klik_ai = b2.button("🤖 Analisis dengan AI (ClassAI)", width="stretch", key=f"{awalan}_btn_ai",
                            disabled=not cfg_ai.aktif)
        if not cfg_ai.aktif:
            b2.caption("Fitur AI dimatikan di config.ini ([asisten_ai] aktif = false).")
        elif not analisis_ai.ada_kunci_ai():
            b2.caption("CLASSAI_API_KEY belum diisi (.env atau Secrets) — tombol offline tetap bisa dipakai.")
        if klik_offline:
            st.session_state[kunci_hasil] = ("Evaluasi Rule-Based (offline, tanpa AI)",
                                             analisis_ai.analisis_offline_rule_based(ringkasan), False)
        if klik_ai:
            kunci = analisis_ai.muat_kunci_ai()
            if not kunci:
                st.session_state[kunci_hasil] = ("Analisis AI tidak tersedia", analisis_ai.PESAN_TANPA_KUNCI, True)
            else:
                with st.spinner("Meminta analisis dari AI..."):
                    teks = analisis_ai.analisis_dengan_ai(ringkasan, cfg_ai.base_url, model, kunci)
                gagal = teks.startswith(("Kredit AI", "API key AI", "Layanan AI", "Tidak bisa", "Nama model",
                                         "Jawaban layanan", "Terjadi kesalahan"))
                st.session_state[kunci_hasil] = (f"Analisis AI ({model})" if not gagal else "Analisis AI tidak tersedia",
                                                 teks, gagal)
        if kunci_hasil in st.session_state:
            judul, teks, gagal = st.session_state[kunci_hasil]
            st.markdown(f"**{judul}**")
            if gagal:
                st.warning(teks)
                st.caption("Tombol 🧮 Evaluasi Otomatis (Rule-Based Offline) di atas selalu bisa dipakai tanpa kunci atau kredit.")
            elif judul.startswith("Evaluasi"):
                st.text(teks)
            else:
                st.markdown(teks)
        st.caption(analisis_ai.PENGINGAT)


# ------------------------------------------------------------------ sidebar
dasar = muat_parameter()
st.sidebar.title("📈 Robot Simulasi HRedu")
st.sidebar.error("SIMULASI SAJA — tanpa uang sungguhan. Mode Indodax tanpa API key; mode Binance memakai key khusus TESTNET.")
mode_awal = st.query_params.get("mode", "simulasi" if DI_CLOUD else "live")
MODE_SIMULASI = "Simulasi Live (Indodax & Binance)"
PILIHAN_MODE = [MODE_SIMULASI, "Paper trading (harga live)", "Backtest (data masa lalu)", "Binance Testnet (uang simulasi)"]
mode = st.sidebar.radio("Pilih mode", PILIHAN_MODE,
                        index={"simulasi": 0, "live": 1, "backtest": 2, "binance": 3}.get(mode_awal, 0),
                        help="Simulasi Live (Indodax & Binance) bisa langsung dipakai di Web App/HP tanpa API key.")
INFO_CLOUD = ("Mode ini membutuhkan robot yang berjalan terus di komputer lokal, jadi tidak tersedia penuh di Web App. "
              "Gunakan mode **Simulasi Live (Indodax & Binance)** di menu samping untuk mencoba trading simulasi dengan harga live.")

# ------------------------------------------------------------------ SIMULASI LIVE (Indodax & Binance) - Web App
if mode == MODE_SIMULASI:
    st.sidebar.success("Mode ini 100% simulasi saldo virtual — tanpa API key, tanpa akun uang asli.")
    st.sidebar.subheader("Parameter simulasi (bisa diubah)")
    bursa = st.sidebar.radio("Pilih bursa", lw.DAFTAR_BURSA, key="live_bursa")
    bw = lw.BAWAAN[bursa]
    mu = bw["mata_uang"]
    kb = "idr" if mu == "Rp" else "usdt"          # kunci widget terpisah per bursa (satuan berbeda)
    pasangan_l = st.sidebar.selectbox("Pasangan koin", lw.PASANGAN[bursa], key=f"live_pair_{kb}")
    if mu == "Rp":
        saldo_l = st.sidebar.number_input("Saldo awal (Rp)", 100_000, 10_000_000_000, int(bw["saldo_awal"]), 500_000, key="live_saldo_idr")
        beli_l = st.sidebar.number_input("Ukuran order awal (Rp)", 10_000, 1_000_000_000, int(bw["beli_awal"]), 50_000, key="live_beli_idr")
    else:
        saldo_l = st.sidebar.number_input("Saldo awal (USDT)", 10.0, 10_000_000.0, float(bw["saldo_awal"]), 100.0, key="live_saldo_usdt")
        beli_l = st.sidebar.number_input("Ukuran order awal (USDT)", 5.0, 1_000_000.0, float(bw["beli_awal"]), 10.0, key="live_beli_usdt")
    jarak_l = st.sidebar.number_input("Jarak step (% turun dari beli terakhir)", 0.01, 50.0, 2.0, 0.25, key=f"live_jarak_{kb}")
    maks_l = st.sidebar.number_input("Maks step tambahan (BATAS)", 0, 30, 5, 1, key=f"live_maks_{kb}")
    tp_l = st.sidebar.number_input("Take profit (% di atas harga rata-rata)", 0.05, 50.0, 1.5, 0.25, key=f"live_tp_{kb}")
    sl_l = st.sidebar.number_input("Stop loss (% di bawah harga rata-rata)", 0.05, 90.0, 8.0, 0.5, key=f"live_sl_{kb}")
    with st.sidebar.expander("Fee & pengali (lanjutan)"):
        pengali_l = st.number_input("Pengali ukuran beli per step", 1.0, 3.0, 1.0, 0.1, key=f"live_pengali_{kb}")
        feeb_l = st.number_input("Fee beli (%)", 0.0, 5.0, float(bw["fee_beli_persen"]), 0.01, format="%.4f", key=f"live_feeb_{kb}")
        feej_l = st.number_input("Fee jual (%)", 0.0, 5.0, float(bw["fee_jual_persen"]), 0.01, format="%.4f", key=f"live_feej_{kb}")
    parameter_l = dict(saldo_awal=float(saldo_l), beli_awal=float(beli_l), jarak_step_persen=float(jarak_l),
                       maks_step_tambahan=int(maks_l), take_profit_persen=float(tp_l), stop_loss_persen=float(sl_l),
                       pengali_ukuran=float(pengali_l), fee_beli_persen=float(feeb_l), fee_jual_persen=float(feej_l))

    # sesi per pengunjung (dict di session_state, tidak menulis file di server)
    def _reset_live():
        st.session_state.live_sesi = None      # dibuat ulang (saldo & riwayat kembali awal) pada run berikutnya
        st.session_state.live_auto = False

    st.session_state.setdefault("live_auto", False)
    sesi = st.session_state.get("live_sesi")
    if sesi is None or sesi["bursa"] != bursa or sesi["pasangan"] != pasangan_l:
        sesi = lw.buat_sesi(bursa, pasangan_l, **parameter_l)
        st.session_state.live_sesi = sesi
        st.session_state.live_auto = False
    else:
        lw.perbarui_parameter(sesi, **parameter_l)
    for w in lw.validasi_sesi(sesi):
        st.sidebar.warning(w)
    st.sidebar.caption(f"Modal maksimal jika semua step terpakai: **{lw.format_uang(sesi['p'].modal_maksimal(), mu)}** "
                       f"({sesi['p'].modal_maksimal() / sesi['p'].saldo_awal * 100:.0f}% dari saldo)")

    st.title("Simulasi Live — Indodax & Binance")
    st.success("✅ " + lw.CATATAN_SIMULASI)
    st.caption("LKP HRedu Global Mandiri · Keputusan beli/jual 100% berbasis aturan (rule-based) · "
               "Bukan nasihat investasi · Tidak menjamin untung")

    c1, c2, c3, c4 = st.columns([1.6, 1.2, 1.2, 1.4])
    if c1.button("📥 Ambil Harga Live (+1 Tick)", width="stretch", type="primary", key="live_btn_tick"):
        lw.ambil_dan_proses(sesi)
    auto = c2.toggle("Auto-Refresh Live", key="live_auto",
                     help="Mengambil harga otomatis selama halaman ini dibuka.")
    detik_l = c3.selectbox("Setiap", [5, 10, 30], index=1, format_func=lambda x: f"{x} detik", key="live_detik",
                           label_visibility="collapsed")
    c4.button("🔄 Reset Simulasi", width="stretch", key="live_btn_reset", on_click=_reset_live)

    @st.fragment(run_every=detik_l if auto else None)
    def panel_live():
        sesi = st.session_state.live_sesi
        # auto-refresh: ambil harga hanya jika sudah lewat interval (mencegah tick ganda setelah klik tombol)
        if st.session_state.get("live_auto") and time.time() - sesi["tick_epoch"] >= detik_l * 0.9:
            lw.ambil_dan_proses(sesi)
        r = lw.ringkasan_live(sesi)
        f = lambda x: lw.format_uang(x, mu)
        if sesi["error"]:
            st.warning(f"{sesi['error']}. Coba tekan tombol lagi sebentar lagi; saldo & riwayat simulasi tetap aman.")
        if r["tick_ke"] == 0:
            st.info("Tekan **📥 Ambil Harga Live (+1 Tick)** atau aktifkan **Auto-Refresh Live** untuk mulai. "
                    "Setiap tick = 1 siklus evaluasi aturan robot.")
        status = "🟢 AUTO-REFRESH AKTIF" if st.session_state.get("live_auto") else "⏸ Manual"
        st.subheader(f"{sesi['pasangan'].upper()} · {sesi['bursa']} · {status}")
        m = st.columns(4)
        m[0].metric("Harga Live", f(r["harga"]) if r["harga"] else "—", help=f"Sumber: {r['sumber'] or '-'}")
        m[0].caption(f"Sumber: {r['sumber'] or '-'} · {sesi['waktu_terakhir'][-8:] or '--:--:--'} WIB · tick ke-{r['tick_ke']}")
        m[1].metric("Saldo Kas", f(r["saldo"]))
        m[2].metric("Posisi & Step", f"{r['step_dipakai']} / {r['step_maks']}",
                    f"{r['koin']:.8g} koin" if r["koin"] > 0 else "tanpa posisi", delta_color="off")
        m[3].metric("Total Nilai Aset", f(r["nilai_aset"]), f"{f(r['untung_rugi'])} ({pct(r['untung_rugi_persen'], 3)})")
        n = st.columns(5)
        tg = r["target"]
        n[0].metric("Harga rata-rata", f(r["harga_rata2"]) if r["koin"] > 0 else "—")
        n[1].metric("Beli berikut di", f(tg["beli_berikut"]) if tg["beli_berikut"] else "—")
        n[2].metric("Take profit di", f(tg["take_profit"]) if tg["take_profit"] else "—")
        n[3].metric("Stop loss di", f(tg["stop_loss"]) if tg["stop_loss"] else "—")
        n[4].metric("U/R terealisasi · floating", f"{f(r['untung_rugi_terealisasi'])} · {f(r['untung_rugi_floating'])}")
        if len(sesi["riwayat_harga"]) >= 2:
            ts0 = sesi["riwayat_harga"][0][0]
            st.pyplot(grafik_live(sesi["riwayat_harga"], [dict(t) for t in sesi["transaksi"] if t["waktu"] >= ts0],
                                  sesi["riwayat_avg"], f"Harga live {sesi['pasangan'].upper()} — {sesi['sumber']} (▲ beli, ▼ jual TP, ✖ jual SL)"),
                      clear_figure=True)
        elif r["tick_ke"] >= 1:
            st.caption("Ambil minimal 2 tick untuk menampilkan grafik pergerakan harga.")
        st.markdown("**Riwayat transaksi simulasi**")
        if sesi["transaksi"]:
            t = pd.DataFrame(sesi["transaksi"][::-1])
            t = t.rename(columns={"koin": "jumlah_koin", "rupiah": "nilai"})
            st.dataframe(t[["waktu_wib", "aksi", "alasan", "harga", "jumlah_koin", "nilai", "fee", "step", "harga_rata2", "untung_rugi"]],
                         width="stretch", height=240)
            st.caption(f"Satuan nilai, fee, dan untung/rugi: {mu}.")
        else:
            st.caption("Belum ada transaksi.")

    panel_live()
    panel_asisten_ai(lw.ringkasan_untuk_ai(st.session_state.live_sesi), "live")
    st.stop()

# ------------------------------------------------------------------ BINANCE TESTNET (pemantau, tanpa order)
if mode.startswith("Binance"):
    import json
    from robot.binance_testnet import BinanceTestnetClient, ErrorBinance, BANNER, muat_kunci
    from robot.binance_bot import FILE_STATE as _FS, FILE_LOG as _FL, FILE_STOP as _FSTOP, rem_darurat_aktif
    from robot.konfigurasi import muat_parameter_binance
    from robot.grafik import grafik_live

    PB = muat_parameter_binance()
    st.sidebar.error("TESTNET - uang simulasi Binance. Halaman ini hanya MEMANTAU; order dikirim oleh jalankan_binance_testnet.py.")
    st.title("Robot Averaging - Binance Spot Testnet")
    st.error(BANNER)
    st.caption("Pasangan dan batas diatur di config.ini bagian [binance_testnet]. API key hanya dibaca dari file .env "
               "oleh robot, tidak pernah ditampilkan di sini.")
    st.sidebar.markdown(f"**Pasangan:** {PB.pasangan}  \n**Beli awal:** {PB.beli_awal_usdt:g} USDT  \n"
                        f"**Step:** {PB.jarak_step_persen:g}% x maks {PB.maks_step_tambahan}  \n"
                        f"**Batas modal:** {PB.maks_modal_usdt:g} USDT  \n"
                        f"**TP / SL:** {PB.take_profit_persen:g}% / {PB.stop_loss_persen:g}%")
    segarkan = st.sidebar.number_input("Segarkan tiap (detik)", 5, 300, 15, 5)

    @st.fragment(run_every=segarkan)
    def panel_binance():
        c1, c2 = st.columns([1, 3])
        if rem_darurat_aktif(_FSTOP):
            c2.warning("REM DARURAT AKTIF: file STOP_ROBOT.txt ada di folder proyek. Robot tidak akan memasang order. Hapus file itu untuk menjalankan lagi.")
        else:
            c2.info("Rem darurat tidak aktif. Untuk menghentikan robot dengan aman, buat file kosong bernama STOP_ROBOT.txt di folder proyek.")
        if c1.button("Cek koneksi publik"):
            try:
                kl = BinanceTestnetClient()
                kl.ping()
                st.success(f"Terhubung ke {kl.base_url}. Harga {PB.pasangan}: {kl.ticker_price(PB.pasangan):,.2f} USDT")
            except ErrorBinance as e:
                st.error(str(e))
        st.caption("API key Testnet terdeteksi di .env: " + ("ya" if muat_kunci() else "belum"))
        if not os.path.exists(_FS):
            st.info("Belum ada data. Mode ini memantau robot Testnet yang dijalankan di komputer sendiri "
                    "(5_BINANCE_TESTNET.bat). Di versi Web App, gunakan mode **Simulasi Live (Indodax & Binance)** "
                    "di menu samping (harga live Binance, saldo virtual, tanpa API key).")
            return
        try:
            with open(_FS, encoding="utf-8") as f:
                s = json.load(f)
        except (OSError, ValueError):
            st.warning("Berkas state Testnet belum bisa dibaca. Coba segarkan beberapa detik lagi.")
            return
        avg = s["modal_posisi"] / s["koin"] if s["koin"] > 0 else 0.0
        h = s.get("harga_terakhir", 0.0)
        st.subheader(f"{s.get('pasangan', PB.pasangan)} - {s.get('status', '')}")
        m = st.columns(5)
        m[0].metric("Harga terakhir", f"{h:,.2f}")
        m[1].metric("Harga rata-rata", f"{avg:,.2f}" if avg else "-")
        m[2].metric("Step terpakai", f"{s['step_dipakai']} / {PB.maks_step_tambahan + 1}")
        m[3].metric("Modal terpakai", f"{s['modal_posisi']:,.2f} / {PB.maks_modal_usdt:,.0f} USDT")
        m[4].metric("U/R terealisasi", f"{s['untung_rugi_terealisasi']:+,.4f} USDT")
        n = st.columns(5)
        n[0].metric("Koin dipegang", f"{s['koin']:.8f}")
        n[1].metric("U/R posisi terbuka", f"{(s['koin'] * h - s['modal_posisi']) if s['koin'] > 0 else 0:+,.4f} USDT")
        n[2].metric("Siklus TP / SL", f"{s['siklus_tp']} / {s['siklus_sl']}")
        n[3].metric("Total fee", f"{s['total_fee_usdt']:,.4f} USDT")
        n[4].metric("Diperbarui (WIB)", s.get("diperbarui", "-")[-8:])
        if s.get("catatan"):
            st.caption("Catatan terakhir: " + s["catatan"])
        rh = [tuple(x) for x in s.get("riwayat_harga", [])]
        trx = []
        if os.path.exists(_FL):
            tdf = pd.read_csv(_FL)
            trx = tdf.to_dict("records")
        if len(rh) >= 2:
            st.pyplot(grafik_live(rh, [t for t in trx if t["waktu"] >= rh[0][0]], [], f"Harga {PB.pasangan} (Testnet)"),
                      clear_figure=True)
        st.markdown("**Riwayat transaksi Testnet**")
        if trx:
            st.dataframe(pd.DataFrame(trx[::-1]).drop(columns=["waktu"], errors="ignore"), width="stretch", height=260)
        else:
            st.caption("Belum ada transaksi.")

    panel_binance()

    def _ringkasan_binance():
        if not os.path.exists(_FS):
            return None
        with open(_FS, encoding="utf-8") as f:
            sb = json.load(f)
        n_trx = len(pd.read_csv(_FL)) if os.path.exists(_FL) else 0
        return analisis_ai.ringkasan_dari_binance(sb, PB, n_trx, sb.get("harga_terakhir", 0.0))

    _rb = _ringkasan_binance()
    if _rb is None:
        with st.expander("🤖 Asisten Analisis AI & Evaluasi Rule-Based"):
            st.info("Eksekusi robot tetap 100% berbasis aturan (rule-based). AI hanya membantu membaca hasil & memberi "
                    "evaluasi belajar, tidak pernah memasang order. Panel aktif setelah robot Testnet punya data.")
    else:
        panel_asisten_ai(_rb, "binance")
    st.stop()

st.sidebar.subheader("Parameter (bisa diubah)")
try:
    pasangan_pilihan = daftar_pasangan_idr()
except Exception:
    pasangan_pilihan = [dasar.pasangan]
if dasar.pasangan not in pasangan_pilihan:
    pasangan_pilihan.insert(0, dasar.pasangan)
pasangan = st.sidebar.selectbox("Pasangan koin", pasangan_pilihan, index=pasangan_pilihan.index(dasar.pasangan))
saldo_awal = st.sidebar.number_input("Saldo simulasi (Rp)", 100_000, 10_000_000_000, int(dasar.saldo_awal), 500_000)
beli_awal = st.sidebar.number_input("Beli awal (Rp)", 10_000, 1_000_000_000, int(dasar.beli_awal), 50_000)
jarak = st.sidebar.number_input("Jarak step (% turun dari beli terakhir)", 0.01, 50.0, float(dasar.jarak_step_persen), 0.25)
pengali = st.sidebar.number_input("Pengali ukuran beli per step", 1.0, 3.0, float(dasar.pengali_ukuran), 0.1)
maks_step = st.sidebar.number_input("Maks step tambahan (BATAS)", 0, 30, int(dasar.maks_step_tambahan), 1)
tp = st.sidebar.number_input("Take profit (% di atas harga rata-rata)", 0.05, 50.0, float(dasar.take_profit_persen), 0.25)
sl = st.sidebar.number_input("Stop loss (% di bawah harga rata-rata)", 0.05, 90.0, float(dasar.stop_loss_persen), 0.5)
jeda = st.sidebar.number_input("Jeda setelah stop loss (jam)", 0.0, 720.0, float(dasar.jeda_setelah_stop_loss_jam), 1.0)
with st.sidebar.expander("Fee Indodax (all-in, taker)"):
    fee_b = st.number_input("Fee beli (%)", 0.0, 5.0, float(dasar.fee_beli_persen), 0.01, format="%.4f")
    fee_j = st.number_input("Fee jual (%)", 0.0, 5.0, float(dasar.fee_jual_persen), 0.01, format="%.4f")

P = dasar.salin(pasangan=pasangan, saldo_awal=saldo_awal, beli_awal=beli_awal, jarak_step_persen=jarak,
                pengali_ukuran=pengali, maks_step_tambahan=int(maks_step), take_profit_persen=tp,
                stop_loss_persen=sl, jeda_setelah_stop_loss_jam=jeda, fee_beli_persen=fee_b,
                fee_jual_persen=fee_j)
for w in P.validasi():
    st.sidebar.warning(w)
st.sidebar.caption(f"Modal maksimal jika semua step terpakai: **{rp(P.modal_maksimal())}** "
                   f"({P.modal_maksimal() / P.saldo_awal * 100:.0f}% dari saldo)")

st.title("Robot Trading Averaging — Simulasi Kelas")
st.caption("LKP HRedu Global Mandiri · Harga asli dari Indodax (data publik) · Saldo bohongan · "
           "Bukan nasihat investasi · Tidak menjamin untung")

# ------------------------------------------------------------------ BACKTEST
if mode.startswith("Backtest"):
    c1, c2, c3 = st.columns(3)
    hari = c1.selectbox("Lama data (hari)", [90, 180, 365], index=2)
    interval = c2.selectbox("Ukuran candle (menit)", [60, 240], index=0)
    c3.write("")
    st.caption("Hasil dihitung ulang otomatis tiap parameter diubah. Data diunduh sekali lalu disimpan.")

    @st.cache_data(ttl=3600, show_spinner="Mengunduh data harga Indodax...")
    def _data(pas, h, iv):
        return ambil_candle(pas, h, iv, cetak=lambda *_: None)

    try:
        df = _data(P.pasangan, hari, interval)
    except ErrorData as e:
        st.error(str(e)); st.stop()
    Pb = P.salin(lama_hari=hari, interval_menit=interval)
    hasil = jalankan_backtest(df, Pb)
    h = hasil["ringkasan"]
    m = st.columns(5)
    m[0].metric("Untung/Rugi", rp(h["untung_rugi"]), pct(h["untung_rugi_persen"]))
    m[1].metric("Perubahan harga koin", pct(h["perubahan_harga_persen"]))
    m[2].metric("Drawdown maksimum", f"{h['maks_drawdown_persen']:.2f}%".replace(".", ","))
    m[3].metric("Transaksi", h["jumlah_transaksi"])
    m[4].metric("Siklus (TP / SL)", f"{h['siklus_tp']} / {h['siklus_sl']}")
    os.makedirs(FOLDER_SEMENTARA, exist_ok=True)
    png = os.path.join(FOLDER_SEMENTARA, "_dashboard_backtest.png")
    grafik_backtest(df, hasil, Pb, png)
    st.image(png, width="stretch")
    with st.expander("Ringkasan lengkap"):
        st.code(teks_ringkasan(h, Pb))
    with st.expander("Riwayat transaksi backtest"):
        if hasil["transaksi"]:
            t = pd.DataFrame(hasil["transaksi"])
            t.insert(0, "waktu_wib", [wib(x) for x in t["waktu"]])
            st.dataframe(t.drop(columns=["waktu"]), width="stretch", height=300)
    panel_asisten_ai(analisis_ai.ringkasan_dari_backtest(h, Pb), "backtest")
    st.stop()

# ------------------------------------------------------------------ PAPER TRADING LIVE
if DI_CLOUD:
    st.info(INFO_CLOUD)
awalan = "dashboard"
if "bot" not in st.session_state:
    st.session_state.bot = PaperTrader(P, awalan=awalan, **({"folder": FOLDER_SEMENTARA} if DI_CLOUD else {}))
    st.session_state.jalan = False
bot: PaperTrader = st.session_state.bot
bot.p = P        # parameter baru langsung dipakai pada putaran berikutnya

b1, b2, b3, b4 = st.columns([1, 1, 1, 3])
if b1.button("▶ Mulai" if not st.session_state.jalan else "⏸ Jeda", width="stretch"):
    st.session_state.jalan = not st.session_state.jalan
    st.rerun()
if b2.button("🔄 Reset saldo", width="stretch"):
    st.session_state.bot = PaperTrader(P, awalan=awalan, reset=True, **({"folder": FOLDER_SEMENTARA} if DI_CLOUD else {}))
    st.session_state.jalan = False
    st.rerun()
detik = b3.number_input("Cek tiap (detik)", 5, 600, int(P.interval_detik), 5, label_visibility="collapsed")
b4.caption("Tekan **Mulai** untuk menjalankan robot dengan harga live. Ganti parameter di kiri kapan saja "
           "(berlaku untuk keputusan berikutnya). Jangan jalankan jalankan_paper.py bersamaan.")


@st.fragment(run_every=detik if st.session_state.jalan else None)
def panel():
    bot = st.session_state.bot
    if st.session_state.jalan or bot.harga_terakhir is None:
        bot.tick()
    if bot.error_terakhir:
        st.warning(f"Gagal mengambil harga: {bot.error_terakhir}")
    r = bot.ringkasan()
    status = "🟢 BERJALAN" if st.session_state.jalan else "⏸ BERHENTI"
    st.subheader(f"{P.pasangan.upper()} · {status}")
    m = st.columns(5)
    m[0].metric("Harga sekarang", rp(r["harga"]))
    m[1].metric("Harga rata-rata", rp(r["harga_rata2"]) if r["koin"] > 0 else "—")
    m[2].metric("Step terpakai", f"{r['step_dipakai']} / {r['step_maks']}")
    m[3].metric("Saldo tunai", rp(r["saldo"]))
    m[4].metric("Nilai akun", rp(r["nilai_akun"]), pct(r["untung_rugi_persen"], 3))
    n = st.columns(5)
    tg = r["target"]
    n[0].metric("Koin dipegang", f"{r['koin']:.8f}")
    n[1].metric("Beli berikut di", rp(tg["beli_berikut"]) if tg["beli_berikut"] else "—")
    n[2].metric("Take profit di", rp(tg["take_profit"]) if tg["take_profit"] else "—")
    n[3].metric("Stop loss di", rp(tg["stop_loss"]) if tg["stop_loss"] else "—")
    n[4].metric("Siklus TP / SL", f"{r['siklus_tp']} / {r['siklus_sl']}")
    if r["jeda_sampai"] > time.time() and r["koin"] == 0:
        st.info(f"Robot istirahat setelah stop loss sampai {wib_detik(r['jeda_sampai'])} WIB.")
    if len(bot.riwayat_harga) >= 2:
        st.pyplot(grafik_live(bot.riwayat_harga, [dict(t) for t in bot.transaksi if t["waktu"] >= bot.riwayat_harga[0][0]],
                              bot.riwayat_avg, f"Harga live {P.pasangan.upper()} (tiap {detik} detik)"),
                  clear_figure=True)
    else:
        st.info("Tekan **Mulai** untuk mengumpulkan harga live.")
    st.markdown("**Riwayat transaksi**")
    if bot.transaksi:
        t = pd.DataFrame(bot.transaksi[::-1])
        t.insert(0, "waktu_wib", [wib_detik(x) for x in t["waktu"]])
        st.dataframe(t[["waktu_wib", "aksi", "alasan", "harga", "koin", "rupiah", "fee", "step", "harga_rata2", "untung_rugi"]],
                     width="stretch", height=240)
    else:
        st.caption("Belum ada transaksi.")
    if not DI_CLOUD:
        st.caption(f"Log CSV: {bot.file_log}")


panel()

_b = st.session_state.bot
panel_asisten_ai(analisis_ai.ringkasan_dari_paper(_b.ringkasan(), P, len(_b.transaksi)), "paper")
