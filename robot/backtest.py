"""MODE 1 - BACKTEST: menguji strategi pada data harga masa lalu (simulasi)."""
from __future__ import annotations
from datetime import datetime, timezone, timedelta
import pandas as pd

from .konfigurasi import Parameter
from . import strategi

WIB = timezone(timedelta(hours=7))


def wib(ts: int) -> str:
    return datetime.fromtimestamp(ts, WIB).strftime("%Y-%m-%d %H:%M")


def _urutan_harga(o, h, l, c):
    """Urutan harga dalam satu candle (perkiraan, karena urutan asli tidak diketahui):
    candle naik (close>=open): open -> low -> high -> close
    candle turun             : open -> high -> low -> close
    Urutan ini pesimis untuk candle naik: harga turun dulu (beli), baru naik."""
    return (o, l, h, c) if c >= o else (o, h, l, c)


def jalankan_backtest(df: pd.DataFrame, p: Parameter) -> dict:
    """Jalankan strategi pada DataFrame candle. Mengembalikan dict hasil lengkap."""
    st = strategi.state_baru(p.saldo_awal)
    transaksi: list[dict] = []
    kurva = []       # (waktu, ekuitas, harga_rata2) per candle
    for r in df.itertuples(index=False):
        for harga in _urutan_harga(r.open, r.high, r.low, r.close):
            transaksi += strategi.proses_harga(st, p, int(r.waktu), harga)
        kurva.append((int(r.waktu), strategi.ekuitas(st, r.close),
                      strategi.harga_rata_rata(st)))
    harga_awal, harga_akhir = float(df.iloc[0].close), float(df.iloc[-1].close)
    nilai_akhir = strategi.ekuitas(st, harga_akhir)
    # nilai akhir jika posisi yang masih terbuka dijual sekarang (sesudah fee jual)
    nilai_akhir_bersih = st["saldo"] + st["koin"] * harga_akhir * (1 - p.fee_jual_persen / 100)
    # pembanding: beli di awal dengan modal yang sama dengan 'modal_maksimal' lalu tahan
    modal_bh = min(p.modal_maksimal(), p.saldo_awal)
    bh = modal_bh * (harga_akhir * (1 - p.fee_jual_persen / 100)) / (harga_awal * (1 + p.fee_beli_persen / 100)) - modal_bh
    dijual = [t for t in transaksi if t["aksi"] == "JUAL"]
    hasil = {
        "periode_awal": wib(int(df.iloc[0].waktu)),
        "periode_akhir": wib(int(df.iloc[-1].waktu)),
        "jumlah_candle": len(df),
        "harga_awal": harga_awal, "harga_akhir": harga_akhir,
        "perubahan_harga_persen": (harga_akhir / harga_awal - 1) * 100,
        "saldo_awal": p.saldo_awal,
        "nilai_akhir": nilai_akhir_bersih,
        "untung_rugi": nilai_akhir_bersih - p.saldo_awal,
        "untung_rugi_persen": (nilai_akhir_bersih / p.saldo_awal - 1) * 100,
        "untung_rugi_terealisasi": sum(t["untung_rugi"] for t in dijual),
        "jumlah_transaksi": len(transaksi),
        "jumlah_beli": st["jumlah_beli"], "jumlah_jual": st["jumlah_jual"],
        "siklus_tp": st["siklus_tp"], "siklus_sl": st["siklus_sl"],
        "siklus_selesai": st["siklus_tp"] + st["siklus_sl"],
        "total_fee": st["total_fee"],
        "maks_drawdown_persen": st["maks_drawdown_persen"],
        "step_tertinggi": st["step_tertinggi"],
        "posisi_terbuka": st["koin"] > 0,
        "koin_tersisa": st["koin"],
        "pembanding_beli_tahan_rp": bh,
        "pembanding_beli_tahan_persen": bh / modal_bh * 100,
        "modal_pembanding": modal_bh,
    }
    return {"ringkasan": hasil, "transaksi": transaksi,
            "kurva": pd.DataFrame(kurva, columns=["waktu", "ekuitas", "harga_rata2"]),
            "state": st}


def teks_ringkasan(h: dict, p: Parameter) -> str:
    r = lambda x: ("-" if x < 0 else "") + f"Rp{abs(x):,.0f}".replace(",", ".")
    persen = lambda x: f"{x:,.2f}%".replace(".", "#").replace(",", ".").replace("#", ",")
    baris = [
        "=" * 62,
        f"HASIL BACKTEST {p.pasangan.upper()}  (SIMULASI, bukan uang sungguhan)",
        "=" * 62,
        f"Periode data      : {h['periode_awal']} s/d {h['periode_akhir']} WIB "
        f"({h['jumlah_candle']} candle {p.interval_menit} menit)",
        f"Harga awal -> akhir: {r(h['harga_awal'])} -> {r(h['harga_akhir'])} "
        f"({persen(h['perubahan_harga_persen'])})",
        f"Saldo awal        : {r(h['saldo_awal'])}",
        f"Nilai akhir       : {r(h['nilai_akhir'])}  (posisi terbuka dihitung dijual, sudah kena fee)",
        f"Untung/Rugi       : {r(h['untung_rugi'])} ({persen(h['untung_rugi_persen'])})",
        f"  - terealisasi   : {r(h['untung_rugi_terealisasi'])} (dari siklus yang sudah ditutup)",
        f"Jumlah transaksi  : {h['jumlah_transaksi']} (beli {h['jumlah_beli']}, jual {h['jumlah_jual']})",
        f"Siklus selesai    : {h['siklus_selesai']} (take profit {h['siklus_tp']}, stop loss {h['siklus_sl']})",
        f"Step tertinggi    : {h['step_tertinggi']} dari maksimal {p.maks_step_tambahan + 1}",
        f"Drawdown maksimum : {persen(h['maks_drawdown_persen'])} (turun terdalam dari puncak nilai akun)",
        f"Total fee         : {r(h['total_fee'])}",
        f"Posisi akhir      : {'MASIH TERBUKA' if h['posisi_terbuka'] else 'tidak ada posisi'}",
        f"Pembanding        : beli lalu tahan {r(h['modal_pembanding'])} = "
        f"{r(h['pembanding_beli_tahan_rp'])} ({persen(h['pembanding_beli_tahan_persen'])})",
        "=" * 62,
        "Catatan: hasil masa lalu TIDAK menjamin hasil masa depan.",
    ]
    return "\n".join(baris)
