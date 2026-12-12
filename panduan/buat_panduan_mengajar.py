"""Membuat Panduan_Mengajar_Robot_Trading_Simulasi.docx dari hasil run nyata (hasil/skenario_kelas.json)."""
import json, os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = {s["kode"]: s for s in json.load(open(os.path.join(AKAR, "hasil", "skenario_kelas.json"), encoding="utf-8"))}
NAVY = RGBColor(0x1F, 0x2A, 0x5A)


def rp(x):
    return ("-" if x < 0 else "") + "Rp" + f"{abs(x):,.0f}".replace(",", ".")


def pc(x, d=2):
    return f"{x:+.{d}f}%".replace(".", ",")


d = Document()
sec = d.sections[0]
sec.page_width, sec.page_height = Cm(21), Cm(29.7)
sec.left_margin = sec.right_margin = Cm(2.0)
sec.top_margin = sec.bottom_margin = Cm(1.8)
st = d.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(10.5)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
st.paragraph_format.space_after = Pt(4)
for n, sz in (("Heading 1", 15), ("Heading 2", 12)):
    h = d.styles[n]; h.font.name = "Calibri"; h.font.size = Pt(sz); h.font.bold = True
    h.font.color.rgb = NAVY; h.paragraph_format.space_before = Pt(10); h.paragraph_format.space_after = Pt(4)


def shade(cell, warna):
    tcPr = cell._tc.get_or_add_tcPr(); s = OxmlElement("w:shd")
    s.set(qn("w:val"), "clear"); s.set(qn("w:color"), "auto"); s.set(qn("w:fill"), warna); tcPr.append(s)


def tabel(kepala, baris, lebar, ukuran=9):
    t = d.add_table(rows=1, cols=len(kepala)); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER; t.autofit = False
    for i, k in enumerate(kepala):
        c = t.rows[0].cells[i]; c.text = ""; r = c.paragraphs[0].add_run(k); r.bold = True
        r.font.size = Pt(ukuran); r.font.color.rgb = RGBColor(255, 255, 255); shade(c, "1F2A5A")
    for b in baris:
        cs = t.add_row().cells
        for i, v in enumerate(b):
            cs[i].text = ""; r = cs[i].paragraphs[0].add_run(str(v)); r.font.size = Pt(ukuran)
            cs[i].paragraphs[0].paragraph_format.space_after = Pt(0)
    for i, w in enumerate(lebar):
        t.columns[i].width = Cm(w)
    for row in t.rows:
        for i, w in enumerate(lebar):
            row.cells[i].width = Cm(w)
    d.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def bullet(teks, tebal=None):
    p = d.add_paragraph(style="List Bullet")
    if tebal:
        p.add_run(tebal).bold = True
    p.add_run(teks); p.paragraph_format.space_after = Pt(1)
    return p


def kotak(teks, warna="FDECEA"):
    t = d.add_table(rows=1, cols=1); t.style = "Table Grid"; c = t.rows[0].cells[0]; shade(c, warna)
    c.text = ""; c.paragraphs[0].add_run(teks).font.size = Pt(10)
    d.add_paragraph().paragraph_format.space_after = Pt(2)


# ---------------- judul
p = d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.LEFT
r = p.add_run("PANDUAN MENGAJAR"); r.bold = True; r.font.size = Pt(22); r.font.color.rgb = NAVY
p = d.add_paragraph(); r = p.add_run("Robot Trading Kripto Simulasi (Paper Trading) — Strategi Averaging"); r.font.size = Pt(14); r.bold = True
d.add_paragraph("LKP HRedu Global Mandiri · Sesi kelas ±90 menit · Peserta: pemula · "
                "Bahan: robot simulasi robot-trading-hredu (harga asli Indodax, saldo bohongan)")
kotak("SIMULASI SAJA. Tidak ada uang sungguhan, tidak ada API key, tidak ada penarikan dana. "
      "Sesi ini mengajarkan cara berpikir dan risiko strategi otomatis — bukan ajakan membeli kripto atau nasihat investasi.")

# ---------------- 1 tujuan
d.add_heading("1. Tujuan pembelajaran", 1)
d.add_paragraph("Setelah sesi ini peserta mampu:")
for t in ["menjelaskan apa itu robot trading, harga rata-rata (averaging), take profit, stop loss, dan fee;",
          "membaca hasil backtest: untung/rugi, jumlah transaksi, jumlah siklus, dan drawdown maksimum;",
          "menjelaskan mengapa strategi averaging butuh batas jumlah step dan stop loss;",
          "membedakan simulasi/backtest dengan kenyataan, serta mengenali tanda skema robot trading yang berisiko atau ilegal."]:
    bullet(t)

# ---------------- 2 persiapan
d.add_heading("2. Persiapan (sebelum kelas)", 1)
for t in ["Instal Python 3 dan jalankan 1_INSTAL.bat (butuh internet, sekali saja). Uji dengan 2_BACKTEST.bat.",
          "Siapkan laptop pengajar + proyektor dan internet stabil. Jalankan 4_DASHBOARD.bat 10 menit sebelum kelas.",
          "Backtest memakai data yang tersimpan, jadi tetap berjalan bila internet putus di tengah kelas; paper trading live butuh internet.",
          "Cetak/tampilkan tabel skenario di bagian 4. Angka di panduan ini dari run nyata pada 9 Desember 2026; "
          "bila Anda menjalankan ulang di tanggal lain, angkanya akan berbeda karena periode datanya bergeser."]:
    bullet(t)

# ---------------- 3 alur
d.add_heading("3. Alur peragaan 90 menit", 1)
tabel(["Menit", "Kegiatan", "Isi / yang diperagakan"], [
    ["0–10", "Pembuka & peringatan", "Apa itu robot trading. Tegaskan: simulasi, tanpa uang sungguhan. Tunjukkan kasus robot MLM (bagian 6) sebagai latar belakang."],
    ["10–25", "Konsep averaging", "Papan tulis: beli awal → harga turun 2% → beli lagi → harga rata-rata turun → jual saat naik 1,5%. Hitung manual dengan 3 step."],
    ["25–40", "Dashboard live", "Buka dashboard mode Paper trading, tekan Mulai. Tunjukkan harga, harga rata-rata, step terpakai, saldo. Ubah jarak step ke angka kecil agar peserta melihat transaksi terjadi."],
    ["40–60", "Backtest 12 bulan", "Jalankan skenario A. Bahas grafik: ▲ beli, ▼ take profit, ✖ stop loss. Lalu skenario B (tanpa stop loss) sebagai pembanding."],
    ["60–75", "Eksperimen kelompok", "Tiap kelompok mengubah SATU parameter (step, take profit, stop loss, maks step, pasangan koin), menjalankan backtest, lalu melaporkan hasil + drawdown."],
    ["75–90", "Diskusi & penutup", "Pertanyaan diskusi (bagian 5), peringatan legalitas, rangkuman: robot bukan mesin uang."],
], [1.7, 3.6, 11.7])

d.add_heading("Cara menjalankan di kelas (ringkas)", 2)
for t in ["Backtest: klik 2_BACKTEST.bat, atau di dashboard pilih mode Backtest dan ubah parameter di panel kiri.",
          "Paper trading live: dashboard → mode Paper trading → Mulai. Log tersimpan di folder hasil/.",
          "Mengubah pengaturan permanen: edit config.ini dengan Notepad."]:
    bullet(t)

# ---------------- 4 skenario
d.add_heading("4. Skenario backtest — angka nyata dari hasil run", 1)
a = S["A_btc_12bulan_default"]
p_ = a["param"]
d.add_paragraph(
    f"Data: candle 1 jam dari Indodax, periode {a['periode_awal']} s/d {a['periode_akhir']} WIB (12 bulan). "
    f"Harga BTC/IDR bergerak dari {rp(a['harga_awal'])} ke {rp(a['harga_akhir'])} ({pc(a['perubahan_harga_persen'],1)}), "
    "jadi periode ini pasar turun — cocok untuk menunjukkan risiko. "
    f"Parameter bawaan: saldo {rp(p_['saldo_awal'])}, beli awal {rp(p_['beli_awal'])}, step {str(p_['jarak_step_persen']).replace('.', ',')}%, "
    f"maks {p_['maks_step_tambahan']} step tambahan, take profit {str(p_['take_profit_persen']).replace('.', ',')}%, "
    f"stop loss {str(p_['stop_loss_persen']).replace('.', ',')}%, fee beli 0,2111% / jual 0,4211% (taker Indodax Pro, IDR).")
baris = []
for k in ["A_btc_12bulan_default", "B_btc_tanpa_stoploss", "C_btc_pengali15", "D_btc_6bulan_terakhir",
          "E_btc_3bulan_terakhir", "F_eth_12bulan", "G_btc_step1_maks10"]:
    s = S[k]
    baris.append([k[0], s["judul"][3:], rp(s["untung_rugi"]), pc(s["untung_rugi_persen"]),
                  pc(s["perubahan_harga_persen"], 1), f"{s['maks_drawdown_persen']:.2f}%".replace(".", ","),
                  s["jumlah_transaksi"], f"{s['siklus_tp']}/{s['siklus_sl']}"])
tabel(["", "Skenario", "Untung/rugi", "%", "Harga koin", "Drawdown maks", "Transaksi", "Siklus TP/SL"], baris,
      [0.6, 6.2, 2.3, 1.4, 1.6, 1.8, 1.4, 1.7], ukuran=8.5)
d.add_paragraph("Catatan: ‘Untung/rugi’ menghitung posisi yang masih terbuka di akhir periode seolah dijual (sudah termasuk fee jual). "
                "Pada semua skenario di atas posisi masih terbuka di akhir periode. ‘Siklus TP/SL’ = jumlah siklus ditutup take profit / stop loss.").runs[0].font.size = Pt(9)

d.add_picture(os.path.join(AKAR, "hasil", "skenario_A_btc_12bulan_default.png"), width=Cm(15.5))
d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
c = d.add_paragraph("Gambar 1. Skenario A: grafik harga BTC/IDR, titik beli (▲), take profit (▼), stop loss (✖), dan kurva nilai akun.")
c.runs[0].italic = True; c.runs[0].font.size = Pt(9)

d.add_heading("Pelajaran dari angka-angka di atas", 2)
b = S["B_btc_tanpa_stoploss"]; cc = S["C_btc_pengali15"]; g = S["G_btc_step1_maks10"]; f = S["F_eth_12bulan"]
bullet(f" Harga BTC turun {abs(a['perubahan_harga_persen']):.1f}%, robot hanya {pc(a['untung_rugi_persen'])} "
       f"({rp(a['untung_rugi'])}) dengan {a['jumlah_transaksi']} transaksi. Membeli lalu menahan {rp(a['modal_pembanding'])} pada periode yang sama "
       f"menghasilkan {rp(a['pembanding_beli_tahan_rp'])} ({pc(a['pembanding_beli_tahan_persen'],1)}). "
       f"Namun total fee robot {rp(a['total_fee'])} — lebih besar dari kerugian bersihnya. Fee itu nyata dan menggerus siklus-siklus kecil.",
       "Skenario A:")
bullet(f" tanpa stop loss, hasil {pc(b['untung_rugi_persen'])} ({rp(b['untung_rugi'])}) dan drawdown {b['maks_drawdown_persen']:.1f}%, "
       f"dibanding A ({pc(a['untung_rugi_persen'])}, drawdown {a['maks_drawdown_persen']:.1f}%). "
       "Stop loss membuat robot mengakui rugi kecil agar tidak terkunci pada posisi yang terus turun.", "Skenario B:")
bullet(f" ukuran beli membesar x1,5 per step menghasilkan {pc(cc['untung_rugi_persen'])} pada periode ini, tetapi drawdown naik menjadi "
       f"{cc['maks_drawdown_persen']:.1f}% (A: {a['maks_drawdown_persen']:.1f}%). Satu periode data tidak membuktikan strategi ini aman; "
       "risikonya lebih besar. Gunakan untuk diskusi, jangan dijadikan rekomendasi.", "Skenario C:")
bullet(f" step lebih rapat (1%) dengan 10 step tambahan hasilnya {pc(g['untung_rugi_persen'])}; "
       f"ETH/IDR (harga {pc(f['perubahan_harga_persen'],1)}) hasilnya {pc(f['untung_rugi_persen'])}. "
       "Parameter dan koin berbeda memberi hasil berbeda; tidak ada pengaturan ajaib.", "Skenario G dan F:")
bullet(f" periode berbeda (6 bulan: {pc(S['D_btc_6bulan_terakhir']['untung_rugi_persen'])}; 3 bulan: {pc(S['E_btc_3bulan_terakhir']['untung_rugi_persen'])}) "
       "membuktikan hasil bergantung pada kondisi pasar saat itu.", "Skenario D dan E:")

d.add_picture(os.path.join(AKAR, "panduan", "gambar", "dashboard_live.png"), width=Cm(9.5))
d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
c = d.add_paragraph("Gambar 2. Dashboard mode Paper trading (harga live Indodax): harga, harga rata-rata, step terpakai, saldo, target beli/TP/SL, dan riwayat transaksi.")
c.runs[0].italic = True; c.runs[0].font.size = Pt(9)

# ---------------- 5 diskusi
d.add_heading("5. Pertanyaan diskusi", 1)
for i, t in enumerate([
    "Mengapa harga rata-rata ikut turun ketika robot membeli lagi di harga lebih murah? Hitung dengan angka sederhana.",
    "Dalam skenario B, apa yang terjadi pada dana jika harga terus turun dan robot tidak punya stop loss? Berapa lama dana ‘nyangkut’?",
    "Mengapa take profit 0,5% hampir pasti rugi di Indodax? (Petunjuk: fee beli + fee jual ≈ 0,63%.)",
    "Skenario C untung pada data ini. Apakah itu berarti strategi itu aman? Apa yang terjadi jika turunnya jauh lebih panjang?",
    "Apa beda backtest dan paper trading? Apa saja yang belum terwakili di keduanya (slippage, order tidak terisi, gangguan server)?",
    "Seorang teman menawarkan robot trading ‘profit 1–8% per bulan’ dengan bonus bila mengajak orang. Pertanyaan apa yang harus diajukan lebih dulu?",
    "Berapa persen dari saldo yang berani Anda alokasikan ke satu robot? Bagaimana menentukan batas rugi yang masuk akal?"], 1):
    p = d.add_paragraph(style="List Number"); p.add_run(t); p.paragraph_format.space_after = Pt(1)

# ---------------- 6 risiko
d.add_heading("6. Peringatan risiko dan legalitas", 1)
for tebal, t in [
    ("Tidak ada jaminan untung. ", "Robot hanya mengeksekusi aturan. Harga kripto sangat fluktuatif dan bisa turun lama (pada data 12 bulan di atas, BTC/IDR turun lebih dari 40%)."),
    ("Nyangkut saat bearish. ", "Averaging menambah pembelian saat harga turun; bila turun terus, modal terkunci dalam kerugian. Karena itu batas jumlah step dan stop loss wajib ada."),
    ("Hasil simulasi bisa terlalu optimis. ", "Backtest tidak memperhitungkan slippage, order yang tidak terisi, gangguan exchange, dan kesalahan manusia."),
    ("Legalitas. ", "Memakai robot untuk belajar atau akun pribadi tidak bermasalah. Menjual robot, mengelola dana orang lain, atau memasarkannya dengan "
                    "skema rekrutmen/bonus berjenjang (MLM) dan bagi hasil adalah wilayah izin OJK/Bappebti. Untuk robot jenis Expert Advisor, pemasaran MLM dan bagi hasil dilarang "
                    "menurut Perba Bappebti 12/2022. Jangan mengajak peserta mendaftar atau merekrut pada skema apa pun."),
    ("Fee dapat berubah. ", "Angka fee dalam robot (beli 0,2111%, jual 0,4211%, taker Indodax Pro IDR, berlaku sejak 25 November 2026) diambil dari informasi resmi Indodax; "
                            "selalu cek di Profil & Setting akun Indodax."),
    ("Uang sungguhan. ", "Versi ini sengaja tanpa fitur trading sungguhan. Bila kelak dikembangkan: API key hanya izin baca + trade, withdraw dimatikan, IP whitelist, nominal kecil dulu.")]:
    bullet(t, tebal)
kotak("Pesan penutup untuk peserta: robot adalah alat bantu disiplin, bukan mesin uang. Jangan pakai dana kebutuhan hidup, "
      "dan curigai janji untung tetap atau ajakan merekrut orang.", "EAF2FF")

out = os.path.join(AKAR, "panduan", "Panduan_Mengajar_Robot_Trading_Simulasi.docx")
d.save(out); print(out)
