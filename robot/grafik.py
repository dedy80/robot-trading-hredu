"""Membuat grafik PNG: harga + titik beli/jual + harga rata-rata + kurva nilai akun."""
from __future__ import annotations
from datetime import datetime, timezone, timedelta
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import FuncFormatter

WIB = timezone(timedelta(hours=7))
def _fmt_juta(x, _):
    teks = f"{x/1e6:,.1f}" if abs(x) < 100e6 else f"{x/1e6:,.0f}"
    return teks.replace(",", "#").replace(".", ",").replace("#", ".") + " jt"


_juta = FuncFormatter(_fmt_juta)


def _tgl(ts):
    return datetime.fromtimestamp(ts, WIB)


def _tandai(ax, transaksi):
    beli = [t for t in transaksi if t["aksi"] == "BELI"]
    tp = [t for t in transaksi if t.get("alasan") == "TAKE_PROFIT"]
    sl = [t for t in transaksi if t.get("alasan") == "STOP_LOSS"]
    if beli:
        ax.scatter([_tgl(t["waktu"]) for t in beli], [t["harga"] for t in beli], marker="^",
                   s=34, color="#16a34a", zorder=5, label=f"Beli ({len(beli)})")
    if tp:
        ax.scatter([_tgl(t["waktu"]) for t in tp], [t["harga"] for t in tp], marker="v",
                   s=60, color="#2563eb", zorder=6, label=f"Jual take profit ({len(tp)})")
    if sl:
        ax.scatter([_tgl(t["waktu"]) for t in sl], [t["harga"] for t in sl], marker="X",
                   s=80, color="#dc2626", zorder=7, label=f"Jual stop loss ({len(sl)})")


def grafik_backtest(df, hasil: dict, p, file_png: str, judul: str | None = None):
    h, trx, kurva = hasil["ringkasan"], hasil["transaksi"], hasil["kurva"]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(13, 8.2), sharex=True,
                                 gridspec_kw={"height_ratios": [3, 1.4]})
    x = [_tgl(t) for t in df["waktu"]]
    a1.plot(x, df["close"], color="#334155", lw=0.9, label="Harga (close)")
    xk = [_tgl(t) for t in kurva["waktu"]]
    avg = kurva["harga_rata2"].where(kurva["harga_rata2"] > 0)
    a1.plot(xk, avg, color="#f59e0b", lw=1.3, drawstyle="steps-post", label="Harga rata-rata posisi")
    _tandai(a1, trx)
    a1.yaxis.set_major_formatter(_juta)
    a1.set_ylabel("Harga (Rp)")
    a1.set_title(judul or f"Backtest {p.pasangan.upper()} | {h['periode_awal'][:10]} s/d {h['periode_akhir'][:10]} | "
                 f"untung/rugi {h['untung_rugi_persen']:+.2f}% | drawdown maks {h['maks_drawdown_persen']:.2f}%",
                 fontsize=11, loc="left")
    a1.grid(alpha=0.25)
    a1.legend(loc="best", fontsize=8)
    a2.plot(xk, kurva["ekuitas"], color="#7c3aed", lw=1.1)
    a2.axhline(p.saldo_awal, color="gray", ls="--", lw=0.8)
    a2.yaxis.set_major_formatter(_juta)
    a2.set_ylabel("Nilai akun (Rp)")
    a2.grid(alpha=0.25)
    a2.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y", tz=WIB))
    fig.text(0.01, 0.005, "SIMULASI - bukan uang sungguhan. Hasil masa lalu tidak menjamin masa depan.",
             fontsize=8, color="#64748b")
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    fig.savefig(file_png, dpi=120)
    plt.close(fig)
    return file_png


def grafik_live(riwayat_harga, transaksi, avg_list, judul="Paper trading live"):
    """riwayat_harga: list (ts, harga); mengembalikan objek figure (untuk dashboard)."""
    fig, ax = plt.subplots(figsize=(10, 4.2))
    if riwayat_harga:
        ax.plot([_tgl(t) for t, _ in riwayat_harga], [h for _, h in riwayat_harga],
                color="#334155", lw=1.2, label="Harga")
    avg_list = [(t, a if a > 0 else float("nan")) for t, a in (avg_list or [])]
    if avg_list:
        ax.plot([_tgl(t) for t, _ in avg_list], [a for _, a in avg_list], color="#f59e0b",
                lw=1.3, drawstyle="steps-post", label="Harga rata-rata")
    _tandai(ax, transaksi)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}".replace(",", ".")))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S", tz=WIB))
    ax.set_title(judul, fontsize=10, loc="left")
    ax.grid(alpha=0.25)
    if riwayat_harga:
        ax.legend(fontsize=8, loc="best")
    fig.tight_layout()
    return fig
