"""Uji otomatis logika robot dengan harga buatan (sintetis) - BUKAN data pasar.
Jalankan:  python tes/tes_strategi.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot.konfigurasi import Parameter
from robot import strategi as S

p = Parameter(saldo_awal=10_000_000, beli_awal=1_000_000, jarak_step_persen=2, pengali_ukuran=1,
              maks_step_tambahan=2, take_profit_persen=1.5, stop_loss_persen=5,
              fee_beli_persen=0.2, fee_jual_persen=0.4, jeda_setelah_stop_loss_jam=1, min_order=10_000)


def jalan(harga_list, p=p):
    st = S.state_baru(p.saldo_awal); trx = []
    for i, h in enumerate(harga_list):
        trx += S.proses_harga(st, p, 1000 + i * 60, h)
    return st, trx


# 1. beli awal + fee
st, t = jalan([100.0])
assert t[0]["alasan"] == "BELI_AWAL" and abs(t[0]["fee"] - 2000) < 1e-6
assert abs(st["koin"] - (1_000_000 - 2000) / 100) < 1e-9

# 2. averaging: turun 2% dari beli terakhir -> beli lagi; harga rata-rata turun
st, t = jalan([100, 97.9, 95.8])
assert [x["step"] for x in t] == [1, 2, 3] and st["step_dipakai"] == 3
assert S.harga_rata_rata(st) < 100 and S.harga_rata_rata(st) > 95.8

# 3. batas step: tidak boleh beli lebih dari 1 + maks_step_tambahan
st, t = jalan([100, 97.9, 95.8, 93.5, 92])
assert st["jumlah_beli"] == 3, st["jumlah_beli"]

# 4. take profit: harga naik 1,5% di atas rata-rata -> jual semua, untung bersih = hasil - modal
st, t = jalan([100, 101.8])
assert t[-1]["alasan"] == "TAKE_PROFIT" and st["koin"] == 0 and st["siklus_tp"] == 1
assert abs(t[-1]["untung_rugi"] - (t[-1]["rupiah"] - 1_000_000)) < 1e-6

# 5. stop loss: turun 5% dari rata-rata -> jual semua + jeda; tidak langsung beli lagi
st, t = jalan([100, 97.9, 95.8, 90, 90, 90])
assert any(x["alasan"] == "STOP_LOSS" for x in t) and st["siklus_sl"] == 1
assert st["koin"] == 0 and st["jumlah_beli"] == 3        # tidak beli lagi saat jeda
assert [x for x in t if x["alasan"] == "STOP_LOSS"][0]["untung_rugi"] < 0

# 6. setelah jeda selesai -> siklus baru
st, t = jalan([100, 97.9, 95.8, 90])
st["jeda_sampai"] = 1000
t2 = S.proses_harga(st, p, 5000, 90)
assert t2 and t2[0]["alasan"] == "BELI_AWAL"

# 7. saldo tidak pernah negatif walau saldo kecil
kecil = p.salin(saldo_awal=1_500_000)
st, t = jalan([100, 97.9, 95.8], kecil)
assert st["saldo"] >= 0

# 8. validasi parameter
assert any("Stop loss" in w for w in Parameter(stop_loss_persen=0).validasi())
print("SEMUA UJI LULUS (8 kelompok uji)")
