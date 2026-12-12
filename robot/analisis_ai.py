"""ASISTEN ANALISIS AI & EVALUASI RULE-BASED (hanya MEMBACA hasil).

Aturan keras modul ini:
  * Modul ini TIDAK PERNAH memasang order, TIDAK mengubah strategi/parameter robot,
    dan TIDAK menulis ke file .env (file .env hanya DIBACA untuk kunci AI).
  * Eksekusi beli/jual robot tetap 100% rule-based (lihat robot/strategi.py).
  * Nilai API key tidak pernah ditampilkan: tidak di UI, tidak di pesan error, tidak di prompt.

Dua cara analisis:
  1. analisis_offline_rule_based(ringkasan)  -> tanpa internet / tanpa API key.
  2. analisis_dengan_ai(ringkasan, ...)      -> memanggil endpoint OpenAI-compatible (ClassAI).
"""
from __future__ import annotations

import os
import re

import requests

FOLDER_PROYEK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_KUNCI_UTAMA = "CLASSAI_API_KEY"
ENV_KUNCI_CADANGAN = "AI_API_KEY"

PENGINGAT = ("Pengingat: analisis ini hanya alat bantu belajar, BUKAN sinyal pasti dan BUKAN jaminan profit. "
             "Hasil masa lalu tidak menjamin hasil masa depan.")

PESAN_TANPA_KUNCI = ("Kredit AI habis atau API key belum diisi — gunakan tombol Analisis Offline Rule-Based di bawah.")

MODEL_PILIHAN = ["deepseek-v4.1-flash", "minimax-m3", "claude-haiku-5.5", "claude-sonnet-5.5", "kai-baik"]

PROMPT_SISTEM = (
    "Kamu adalah asisten pengajar trading untuk pemula di LKP HRedu Global Mandiri. "
    "Jawab SELALU dalam Bahasa Indonesia yang sederhana, ramah, dan singkat (maksimal sekitar 350 kata). "
    "Tugasmu HANYA membaca ringkasan hasil simulasi robot trading berbasis aturan (rule-based averaging) "
    "dan menjelaskannya untuk bahan belajar. Kamu tidak memasang order, tidak memberi sinyal beli/jual, "
    "tidak menebak harga, dan tidak menyuruh mengubah pengaturan akun apa pun. "
    "Susun jawaban dengan TEPAT 3 bagian berjudul:\n"
    "1. Ringkasan Performa\n"
    "2. Evaluasi Aturan Rule-Based (jarak step, take profit, stop loss, fee)\n"
    "3. Pelajaran & Catatan Risiko\n"
    "Wajib akhiri jawaban dengan pengingat bahwa ini alat bantu belajar, bukan sinyal pasti dan bukan jaminan profit."
)

# ----------------------------------------------------------------------------------------------
#  Ringkasan -> data aman
# ----------------------------------------------------------------------------------------------
# Hanya kunci berikut yang boleh masuk ke analisis/prompt (daftar putih). Apa pun di luar daftar dibuang.
KUNCI_ANGKA = [
    "saldo_awal", "untung_rugi", "untung_rugi_persen", "perubahan_harga_persen", "jumlah_transaksi",
    "jumlah_beli", "jumlah_jual", "siklus_tp", "siklus_sl", "total_fee", "maks_drawdown_persen",
    "step_tertinggi", "step_maks", "jarak_step_persen", "take_profit_persen", "stop_loss_persen",
    "fee_beli_persen", "fee_jual_persen", "pengali_ukuran", "maks_step_tambahan", "modal_maksimal",
    "pembanding_beli_tahan_persen", "untung_rugi_terealisasi",
]
KUNCI_TEKS = ["mode", "pasangan", "mata_uang", "periode"]
KUNCI_BOOL = ["posisi_terbuka"]

POLA_RAHASIA = [
    re.compile(r"(?i)bearer\s+[A-Za-z0-9._\-]{8,}"),
    re.compile(r"\bsk-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"(?i)(api[_-]?key|secret|token|password)\s*[=:]\s*\S+"),
    re.compile(r"\b[A-Za-z0-9]{40,}\b"),
]


def bersihkan_teks(teks, rahasia_tambahan=()) -> str:
    """Hapus pola rahasia (API key, secret, bearer token) dari teks apa pun sebelum ditampilkan/dikirim."""
    teks = str(teks)
    for r in rahasia_tambahan:
        if r and len(str(r)) >= 4:
            teks = teks.replace(str(r), "[DISEMBUNYIKAN]")
    for pola in POLA_RAHASIA:
        teks = pola.sub("[DISEMBUNYIKAN]", teks)
    return teks


def bersihkan_ringkasan(ringkasan: dict) -> dict:
    """Ambil hanya field yang aman (daftar putih). Angka dipaksa menjadi float, teks dibersihkan & dipendekkan."""
    aman: dict = {}
    for k in KUNCI_ANGKA:
        v = ringkasan.get(k)
        if isinstance(v, bool) or v is None:
            continue
        try:
            aman[k] = float(v)
        except (TypeError, ValueError):
            continue
    for k in KUNCI_TEKS:
        v = ringkasan.get(k)
        if v is not None:
            aman[k] = bersihkan_teks(v)[:60]
    for k in KUNCI_BOOL:
        if k in ringkasan:
            aman[k] = bool(ringkasan[k])
    return aman


def ringkasan_dari_backtest(h: dict, p, mode: str = "Backtest") -> dict:
    """Ubah hasil jalankan_backtest()['ringkasan'] + Parameter menjadi ringkasan seragam."""
    return bersihkan_ringkasan({
        "mode": mode, "pasangan": p.pasangan.upper(), "mata_uang": "Rp",
        "periode": f"{h.get('periode_awal', '')} s/d {h.get('periode_akhir', '')} WIB",
        "saldo_awal": h["saldo_awal"], "untung_rugi": h["untung_rugi"],
        "untung_rugi_persen": h["untung_rugi_persen"],
        "untung_rugi_terealisasi": h.get("untung_rugi_terealisasi"),
        "perubahan_harga_persen": h.get("perubahan_harga_persen"),
        "jumlah_transaksi": h["jumlah_transaksi"], "jumlah_beli": h.get("jumlah_beli"),
        "jumlah_jual": h.get("jumlah_jual"),
        "siklus_tp": h["siklus_tp"], "siklus_sl": h["siklus_sl"], "total_fee": h["total_fee"],
        "maks_drawdown_persen": h["maks_drawdown_persen"], "step_tertinggi": h["step_tertinggi"],
        "step_maks": p.maks_step_tambahan + 1, "posisi_terbuka": h["posisi_terbuka"],
        "jarak_step_persen": p.jarak_step_persen, "take_profit_persen": p.take_profit_persen,
        "stop_loss_persen": p.stop_loss_persen, "fee_beli_persen": p.fee_beli_persen,
        "fee_jual_persen": p.fee_jual_persen, "pengali_ukuran": p.pengali_ukuran,
        "modal_maksimal": p.modal_maksimal(),
        "pembanding_beli_tahan_persen": h.get("pembanding_beli_tahan_persen"),
    })


def ringkasan_dari_paper(r: dict, p, jumlah_transaksi: int) -> dict:
    """Ubah PaperTrader.ringkasan() + Parameter menjadi ringkasan seragam."""
    return bersihkan_ringkasan({
        "mode": "Paper trading", "pasangan": p.pasangan.upper(), "mata_uang": "Rp",
        "saldo_awal": p.saldo_awal, "untung_rugi": r["untung_rugi"], "untung_rugi_persen": r["untung_rugi_persen"],
        "jumlah_transaksi": jumlah_transaksi, "siklus_tp": r["siklus_tp"], "siklus_sl": r["siklus_sl"],
        "total_fee": r["total_fee"], "maks_drawdown_persen": r["maks_drawdown_persen"],
        "step_tertinggi": r["step_dipakai"], "step_maks": r["step_maks"], "posisi_terbuka": r["koin"] > 0,
        "jarak_step_persen": p.jarak_step_persen, "take_profit_persen": p.take_profit_persen,
        "stop_loss_persen": p.stop_loss_persen, "fee_beli_persen": p.fee_beli_persen,
        "fee_jual_persen": p.fee_jual_persen, "pengali_ukuran": p.pengali_ukuran,
        "modal_maksimal": p.modal_maksimal(),
    })


def ringkasan_dari_binance(s: dict, pb, jumlah_transaksi: int, harga: float = 0.0) -> dict:
    """Ubah isi state_binance_testnet.json + ParameterBinance menjadi ringkasan seragam (USDT)."""
    ur_real = float(s.get("untung_rugi_terealisasi", 0.0))
    koin, modal = float(s.get("koin", 0.0)), float(s.get("modal_posisi", 0.0))
    ur_terbuka = (koin * harga - modal) if (koin > 0 and harga > 0) else 0.0
    ur = ur_real + ur_terbuka
    modal_rencana = pb.modal_rencana()
    return bersihkan_ringkasan({
        "mode": "Binance Testnet", "pasangan": pb.pasangan, "mata_uang": "USDT",
        "saldo_awal": modal_rencana, "untung_rugi": ur,
        "untung_rugi_persen": (ur / modal_rencana * 100) if modal_rencana else 0.0,
        "untung_rugi_terealisasi": ur_real, "jumlah_transaksi": jumlah_transaksi,
        "siklus_tp": s.get("siklus_tp", 0), "siklus_sl": s.get("siklus_sl", 0),
        "total_fee": s.get("total_fee_usdt", 0.0), "step_tertinggi": s.get("step_dipakai", 0),
        "step_maks": pb.maks_step_tambahan + 1, "posisi_terbuka": koin > 0,
        "jarak_step_persen": pb.jarak_step_persen, "take_profit_persen": pb.take_profit_persen,
        "stop_loss_persen": pb.stop_loss_persen, "pengali_ukuran": pb.pengali_ukuran,
        "modal_maksimal": pb.maks_modal_usdt,
    })


# ----------------------------------------------------------------------------------------------
#  1. ANALISIS OFFLINE RULE-BASED
# ----------------------------------------------------------------------------------------------
def _uang(x: float, mu: str) -> str:
    if mu == "Rp":
        return ("-" if x < 0 else "") + f"Rp{abs(x):,.0f}".replace(",", ".")
    return f"{x:+,.2f} {mu}" if mu else f"{x:+,.2f}"


def _pct(x: float, d: int = 2) -> str:
    return f"{x:.{d}f}%".replace(".", ",")


def analisis_offline_rule_based(ringkasan: dict) -> str:
    """Evaluasi lokal berbasis aturan (tanpa API key & tanpa internet). Mengembalikan teks Bahasa Indonesia."""
    r = bersihkan_ringkasan(ringkasan or {})
    g = lambda k, d=0.0: float(r.get(k, d) or 0.0)
    mu = r.get("mata_uang", "")
    mode = r.get("mode", "Simulasi")
    pasangan = r.get("pasangan", "-")
    ur, ur_pct = g("untung_rugi"), g("untung_rugi_persen")
    tp_n, sl_n = int(g("siklus_tp")), int(g("siklus_sl"))
    siklus = tp_n + sl_n
    trx = int(g("jumlah_transaksi"))
    fee = g("total_fee")
    tp, sl, jarak = g("take_profit_persen"), g("stop_loss_persen"), g("jarak_step_persen")
    fb, fj = g("fee_beli_persen"), g("fee_jual_persen")
    step_t, step_m = int(g("step_tertinggi")), int(g("step_maks"))
    terbuka = bool(r.get("posisi_terbuka", False))

    out = [f"EVALUASI OTOMATIS RULE-BASED (offline) — {mode} {pasangan}"]
    if r.get("periode"):
        out.append(f"Periode: {r['periode']}")
    out.append("")

    # ---- 1. performa
    out.append("1) RINGKASAN PERFORMA")
    if trx == 0:
        out.append("- Belum ada transaksi: robot belum menemukan kondisi beli menurut aturannya (atau data/waktu jalan terlalu "
                   "singkat). Belum ada hasil yang bisa dinilai; jalankan lebih lama atau coba periode data lain.")
    else:
        if abs(ur) < 1e-9:
            arah = "impas (tidak untung dan tidak rugi)"
        else:
            arah = "UNTUNG" if ur > 0 else "RUGI"
        out.append(f"- Hasil bersih: {_uang(ur, mu)} ({_pct(ur_pct)} dari modal acuan) -> {arah}.")
        out.append(f"- {trx} transaksi, {siklus} siklus selesai (take profit {tp_n}, stop loss {sl_n}).")
        if terbuka:
            out.append("- Masih ada posisi terbuka: angka untung/rugi memakai harga terakhir, dan bisa berubah saat harga bergerak.")
        if "perubahan_harga_persen" in r:
            out.append(f"- Harga koin berubah {_pct(g('perubahan_harga_persen'))} pada periode ini (konteks pasar naik/turun).")
        if "pembanding_beli_tahan_persen" in r:
            out.append(f"- Pembanding beli-lalu-tahan: {_pct(g('pembanding_beli_tahan_persen'))} "
                       f"(robot {_pct(ur_pct)}). Bandingkan untuk melihat apakah robot benar-benar lebih baik.")
        if "maks_drawdown_persen" in r:
            out.append(f"- Penurunan nilai akun terdalam (drawdown): {_pct(g('maks_drawdown_persen'))}.")
    out.append("")

    # ---- 2. evaluasi aturan
    out.append("2) EVALUASI ATURAN RULE-BASED")
    if tp > 0 and sl > 0:
        rasio = sl / tp
        out.append(f"- Rasio TP:SL = {tp:g}% : {sl:g}% (1 : {rasio:.1f}). Satu kali kena stop loss menghapus kira-kira "
                   f"{rasio:.1f} kali untung dari satu take profit.")
        win_min = sl / (tp + sl) * 100
        out.append(f"- Agar impas (di luar fee), kira-kira {win_min:.0f}% siklus harus berakhir di take profit.")
        if siklus > 0:
            win = tp_n / siklus * 100
            ket = "di atas" if win >= win_min else "di bawah"
            out.append(f"- Kenyataan: {win:.0f}% siklus berakhir take profit ({ket} syarat impas {win_min:.0f}%).")
        if rasio >= 4:
            out.append("- Stop loss jauh lebih lebar dari take profit: strategi ini sering untung kecil, tetapi sesekali rugi besar. "
                       "Cocok didiskusikan sebagai 'naik tangga, turun lift'.")
    else:
        out.append("- Take profit / stop loss belum terisi dengan benar; aturan batas rugi WAJIB ada.")

    if fb or fj:
        total_fee_persen = fb + fj
        out.append(f"- Fee beli+jual per siklus ≈ {_pct(total_fee_persen, 3)}. Take profit {tp:g}% "
                   f"-> sisa bersih ≈ {_pct(tp - total_fee_persen, 3)} per siklus sebelum faktor lain.")
        if tp <= total_fee_persen:
            out.append("- PERINGATAN: take profit tidak lebih besar dari total fee, sehingga take profit pun bisa berakhir rugi.")
        elif tp < total_fee_persen * 2:
            out.append("- Fee memakan lebih dari separuh target take profit: keuntungan per siklus sangat tipis.")
    if fee > 0 and trx > 0:
        kotor = ur + fee
        if kotor > 0 and ur > 0:
            out.append(f"- Total fee {_uang(fee, mu)} = {fee / kotor * 100:.0f}% dari untung sebelum fee.")
        elif ur <= 0:
            out.append(f"- Total fee {_uang(fee, mu)} ikut memperberat hasil; tanpa fee, hasil bersih sekitar {_uang(ur + fee, mu)}.")
        else:
            out.append(f"- Total fee: {_uang(fee, mu)}.")

    if jarak > 0 and sl > 0 and tp > 0:
        n_tambahan = max(step_m - 1, 0)
        out.append(f"- Jarak step {jarak:g}% vs take profit {tp:g}% vs stop loss {sl:g}%:")
        if jarak < tp:
            out.append("  * Jarak step lebih kecil dari take profit: robot cepat menambah beli, tapi harga rata-rata ikut cepat "
                       "turun sehingga take profit lebih mudah tercapai; konsekuensinya modal cepat terpakai.")
        elif jarak > sl:
            out.append("  * Jarak step lebih lebar dari stop loss: stop loss bisa tersentuh sebelum step berikutnya sempat terbeli, "
                       "jadi fitur averaging nyaris tidak bekerja.")
        else:
            out.append("  * Jarak step berada di antara take profit dan stop loss: susunan yang wajar untuk bahan belajar.")
        if n_tambahan > 0:
            total_turun = (1 - (1 - jarak / 100) ** n_tambahan) * 100
            out.append(f"  * Jika semua {n_tambahan} step tambahan terpakai, harga sudah turun ≈ {_pct(total_turun, 1)} dari beli awal "
                       f"(stop loss {sl:g}% dihitung dari harga rata-rata).")
        if step_m > 0:
            out.append(f"  * Step tertinggi yang terpakai: {step_t} dari {step_m}.")
            if step_t >= step_m:
                out.append("  * Seluruh step habis terpakai: kalau harga turun lagi, robot tidak punya peluru beli dan hanya menunggu "
                           "take profit atau stop loss.")
    out.append("")

    # ---- 3. pelajaran & risiko
    out.append("3) PELAJARAN & CATATAN RISIKO (bahan diskusi kelas)")
    if trx == 0:
        out.append("- Pelajaran: robot rule-based hanya bertindak bila aturan terpenuhi. Tidak ada transaksi bukan berarti rusak.")
    elif ur > 0 and sl_n == 0:
        out.append("- Untung tanpa stop loss belum membuktikan strategi aman: bisa jadi periodenya belum pernah turun cukup dalam. "
                   "Tanyakan ke siswa: 'apa yang terjadi bila harga turun terus?'")
    elif ur > 0:
        out.append(f"- Untung walau ada {sl_n} stop loss: perhatikan apakah untung dari banyak take profit kecil cukup menutup kerugian SL.")
    elif ur < 0 and sl_n >= max(2, tp_n):
        out.append("- Banyak stop loss: pasar cenderung turun jauh/berkepanjangan pada periode ini. Averaging tidak melindungi dari tren "
                   "turun; ini contoh nyata mengapa batas rugi dan batas modal wajib ada.")
    elif ur < 0 and terbuka:
        out.append("- Rugi sementara pada posisi terbuka: belum terealisasi, tetapi tetap risiko. Diskusikan kapan posisi sebaiknya ditutup menurut aturan.")
    elif ur < 0:
        out.append("- Hasil negatif: periksa apakah fee, stop loss terlalu lebar, atau tren turun yang dominan.")
    else:
        out.append("- Hasil impas: bandingkan dengan biaya waktu dan risiko yang ditanggung.")
    out.append("- Averaging menambah beli saat harga turun: modal yang terpakai membesar tepat saat pasar paling lemah.")
    out.append("- Simulasi tidak memodelkan slippage, order gagal, atau gangguan koneksi; kondisi nyata bisa lebih buruk.")
    if g("pengali_ukuran", 1.0) > 1.3:
        out.append("- Pengali ukuran > 1,3 meningkatkan risiko (ukuran beli membesar saat harga turun, ala martingale).")
    if g("modal_maksimal") and g("saldo_awal") and g("modal_maksimal") > g("saldo_awal"):
        out.append("- Modal maksimal rencana melebihi saldo: step terakhir mungkin tidak bisa dibeli.")
    out.append("- Diskusi: ubah satu parameter (mis. jarak step) lalu bandingkan hasilnya. Jangan ubah banyak hal sekaligus.")
    out.append("")
    out.append("Eksekusi robot tetap 100% rule-based; evaluasi ini tidak memasang order dan tidak mengubah pengaturan.")
    out.append(PENGINGAT)
    return "\n".join(out)


# ----------------------------------------------------------------------------------------------
#  2. KUNCI AI
# ----------------------------------------------------------------------------------------------
def _baca_env(path: str) -> dict:
    hasil: dict = {}
    if not path or not os.path.exists(path):
        return hasil
    try:
        with open(path, encoding="utf-8-sig") as f:
            for baris in f:
                baris = baris.strip()
                if not baris or baris.startswith("#") or "=" not in baris:
                    continue
                k, v = baris.split("=", 1)
                hasil[k.strip()] = v.strip().strip('"').strip("'")
    except OSError:
        return {}
    return hasil


def _kunci_valid(nilai) -> str | None:
    nilai = str(nilai or "").strip()
    if nilai and not nilai.lower().startswith("isi_") and not nilai.lower().startswith("your"):
        return nilai
    return None


def _baca_secrets(nama: str) -> str:
    """Baca satu nilai dari st.secrets (Streamlit Cloud). Aman dipanggil di luar Streamlit atau saat
    secrets.toml tidak ada: semua error ditelan dan hasilnya string kosong. Nilai TIDAK pernah dicetak."""
    try:
        import streamlit as st
        nilai = st.secrets.get(nama)
        return str(nilai) if nilai is not None else ""
    except Exception:
        return ""


def muat_kunci_ai(path_env: str | None = None, pakai_secrets: bool = True) -> str | None:
    """Baca CLASSAI_API_KEY (cadangan: AI_API_KEY) dengan urutan: os.environ -> file .env -> st.secrets
    (Streamlit Community Cloud). Hanya MEMBACA.
    Mengembalikan None bila belum diisi / masih teks contoh. Nilai kunci hanya untuk dipakai klien AI;
    JANGAN dicetak atau ditampilkan di UI (gunakan ada_kunci_ai() untuk status)."""
    path = path_env if path_env else os.path.join(FOLDER_PROYEK, ".env")
    env = _baca_env(path)
    for nama in (ENV_KUNCI_UTAMA, ENV_KUNCI_CADANGAN):
        nilai = _kunci_valid(os.environ.get(nama)) or _kunci_valid(env.get(nama))
        if not nilai and pakai_secrets:
            nilai = _kunci_valid(_baca_secrets(nama))
        if nilai:
            return nilai
    return None


def ada_kunci_ai(path_env: str | None = None, pakai_secrets: bool = True) -> bool:
    """Hanya True/False: apakah kunci AI sudah diisi. Aman ditampilkan di UI."""
    return muat_kunci_ai(path_env, pakai_secrets) is not None


# ----------------------------------------------------------------------------------------------
#  3. KLIEN AI (OpenAI-compatible)
# ----------------------------------------------------------------------------------------------
def susun_prompt_pengguna(ringkasan: dict) -> str:
    """Prompt pengguna dari ringkasan yang SUDAH dibersihkan (daftar putih). Tidak berisi rahasia apa pun."""
    r = bersihkan_ringkasan(ringkasan or {})
    baris = ["Berikut ringkasan hasil simulasi robot trading (rule-based averaging). Analisislah untuk siswa pemula:"]
    for k in KUNCI_TEKS + KUNCI_BOOL + KUNCI_ANGKA:
        if k in r:
            v = r[k]
            baris.append(f"- {k}: {round(v, 4) if isinstance(v, float) else v}")
    return "\n".join(baris)


def _pesan_error_http(status: int) -> str:
    if status in (401, 403):
        return ("API key AI tidak valid atau tidak punya izin (kode " + str(status) + "). Periksa CLASSAI_API_KEY di file .env "
                "— atau gunakan tombol Analisis Offline Rule-Based di bawah.")
    if status == 402:
        return PESAN_TANPA_KUNCI
    if status == 429:
        return ("Layanan AI sedang membatasi permintaan atau kredit habis (kode 429). Tunggu sebentar lalu coba lagi — "
                "atau gunakan tombol Analisis Offline Rule-Based di bawah.")
    if status == 404:
        return "Nama model atau alamat layanan AI tidak ditemukan (kode 404). Coba pilih model lain di panel atau gunakan Analisis Offline Rule-Based."
    if status >= 500:
        return (f"Layanan AI sedang bermasalah (kode {status}). Coba lagi nanti atau gunakan Analisis Offline Rule-Based.")
    return f"Layanan AI menolak permintaan (kode {status}). Gunakan tombol Analisis Offline Rule-Based di bawah."


def analisis_dengan_ai(ringkasan: dict, base_url: str, model: str, api_key: str, timeout: int = 30) -> str:
    """Minta analisis dari endpoint OpenAI-compatible POST {base_url}/chat/completions.
    Selalu mengembalikan teks (hasil analisis ATAU pesan error ramah berbahasa Indonesia); tidak pernah melempar
    exception dan tidak pernah memuat nilai API key."""
    if not api_key or not str(api_key).strip():
        return PESAN_TANPA_KUNCI
    url = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "messages": [{"role": "system", "content": PROMPT_SISTEM},
                     {"role": "user", "content": susun_prompt_pengguna(ringkasan)}],
        "temperature": 0.3,
        "max_tokens": 900,
    }
    headers = {"Authorization": f"Bearer {api_key.strip()}", "Content-Type": "application/json"}
    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=timeout)
    except requests.exceptions.Timeout:
        return ("Layanan AI tidak menjawab tepat waktu. Coba lagi, pilih model lain, atau gunakan tombol "
                "Analisis Offline Rule-Based di bawah.")
    except requests.exceptions.RequestException:
        return ("Tidak bisa terhubung ke layanan AI (periksa internet). Gunakan tombol Analisis Offline Rule-Based di bawah.")
    except Exception:
        return "Terjadi kesalahan saat memanggil layanan AI. Gunakan tombol Analisis Offline Rule-Based di bawah."
    status = getattr(resp, "status_code", 0)
    if status != 200:
        return _pesan_error_http(int(status or 0))
    try:
        teks = resp.json()["choices"][0]["message"]["content"]
    except Exception:
        return "Jawaban layanan AI tidak dapat dibaca. Gunakan tombol Analisis Offline Rule-Based di bawah."
    teks = bersihkan_teks((teks or "").strip(), rahasia_tambahan=(api_key,))
    if not teks:
        return "Layanan AI mengirim jawaban kosong. Gunakan tombol Analisis Offline Rule-Based di bawah."
    if "bukan sinyal" not in teks.lower() and "jaminan" not in teks.lower():
        teks += "\n\n" + PENGINGAT
    return teks
