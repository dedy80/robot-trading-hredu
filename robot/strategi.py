"""Mesin strategi AVERAGING (DCA turun) dengan batas step dan stop loss.

Mesin ini dipakai bersama oleh backtest, paper trading, dan dashboard, sehingga
logikanya satu saja. SEMUA TRANSAKSI DI SINI ADALAH SIMULASI: tidak ada koneksi
ke akun exchange, tidak ada API key, tidak ada penarikan dana.

Aturan singkat:
 1. Siklus baru -> beli awal (Rp 'beli_awal').
 2. Jika harga turun 'jarak_step_persen' dari HARGA BELI TERAKHIR -> beli lagi
    (maksimal 'maks_step_tambahan' kali). Ini yang disebut "averaging".
 3. Jika harga naik 'take_profit_persen' di atas HARGA RATA-RATA -> jual semua (untung).
 4. Jika harga turun 'stop_loss_persen' di bawah HARGA RATA-RATA -> jual semua (batas rugi).
 5. Setelah stop loss, istirahat 'jeda_setelah_stop_loss_jam' jam, lalu siklus baru.
"""
from __future__ import annotations
import copy
from .konfigurasi import Parameter


def state_baru(saldo_awal: float) -> dict:
    return {
        "saldo": float(saldo_awal),      # uang simulasi (Rp)
        "saldo_awal": float(saldo_awal),
        "koin": 0.0,                     # jumlah koin yang dipegang
        "modal_posisi": 0.0,             # total Rp yang keluar utk posisi ini (termasuk fee)
        "step_dipakai": 0,               # 0 = belum ada posisi; 1 = beli awal; 2 = +1 step ...
        "harga_beli_terakhir": 0.0,
        "ukuran_beli_berikut": 0.0,
        "jeda_sampai": 0,                # epoch detik; robot tidak membeli sebelum waktu ini
        "siklus_tp": 0,                  # jumlah siklus ditutup dengan take profit
        "siklus_sl": 0,                  # jumlah siklus ditutup dengan stop loss
        "total_fee": 0.0,
        "puncak_ekuitas": float(saldo_awal),
        "maks_drawdown_persen": 0.0,
        "step_tertinggi": 0,
        "jumlah_beli": 0,
        "jumlah_jual": 0,
    }


def harga_rata_rata(state: dict) -> float:
    return state["modal_posisi"] / state["koin"] if state["koin"] > 0 else 0.0


def ekuitas(state: dict, harga: float) -> float:
    """Saldo + nilai koin pada harga pasar (belum dikurangi fee jual)."""
    return state["saldo"] + state["koin"] * harga


def target_harga(state: dict, p: Parameter) -> dict:
    """Harga-harga penting yang sedang ditunggu robot (untuk ditampilkan)."""
    if state["koin"] <= 0:
        return {"beli_berikut": None, "take_profit": None, "stop_loss": None}
    avg = harga_rata_rata(state)
    bisa_beli = state["step_dipakai"] - 1 < p.maks_step_tambahan
    return {
        "beli_berikut": state["harga_beli_terakhir"] * (1 - p.jarak_step_persen / 100) if bisa_beli else None,
        "take_profit": avg * (1 + p.take_profit_persen / 100),
        "stop_loss": avg * (1 - p.stop_loss_persen / 100),
    }


def _beli(state, p, ts, harga_tick, harga_eksekusi, rupiah, alasan):
    rupiah = min(rupiah, state["saldo"])
    if rupiah < p.min_order:
        return None
    fee = rupiah * p.fee_beli_persen / 100
    koin = (rupiah - fee) / harga_eksekusi
    state["saldo"] -= rupiah
    state["koin"] += koin
    state["modal_posisi"] += rupiah
    state["step_dipakai"] += 1
    state["harga_beli_terakhir"] = harga_tick   # patokan step = harga pasar (last), bukan harga eksekusi
    state["ukuran_beli_berikut"] = rupiah * p.pengali_ukuran
    state["total_fee"] += fee
    state["jumlah_beli"] += 1
    state["step_tertinggi"] = max(state["step_tertinggi"], state["step_dipakai"])
    return {"waktu": ts, "aksi": "BELI", "alasan": alasan, "harga": harga_eksekusi,
            "koin": koin, "rupiah": rupiah, "fee": fee,
            "step": state["step_dipakai"], "harga_rata2": harga_rata_rata(state),
            "untung_rugi": 0.0, "saldo_setelah": state["saldo"]}


def _jual_semua(state, p, ts, harga_eksekusi, alasan):
    kotor = state["koin"] * harga_eksekusi
    fee = kotor * p.fee_jual_persen / 100
    bersih = kotor - fee
    untung = bersih - state["modal_posisi"]
    step = state["step_dipakai"]
    avg = harga_rata_rata(state)
    koin = state["koin"]
    state["saldo"] += bersih
    state["total_fee"] += fee
    state["jumlah_jual"] += 1
    state["koin"] = 0.0
    state["modal_posisi"] = 0.0
    state["step_dipakai"] = 0
    state["harga_beli_terakhir"] = 0.0
    if alasan == "TAKE_PROFIT":
        state["siklus_tp"] += 1
    else:
        state["siklus_sl"] += 1
        state["jeda_sampai"] = ts + int(p.jeda_setelah_stop_loss_jam * 3600)
    return {"waktu": ts, "aksi": "JUAL", "alasan": alasan, "harga": harga_eksekusi,
            "koin": koin, "rupiah": bersih, "fee": fee, "step": step,
            "harga_rata2": avg, "untung_rugi": untung, "saldo_setelah": state["saldo"]}


def proses_harga(state: dict, p: Parameter, ts: int, harga: float,
                 ask: float | None = None, bid: float | None = None) -> list[dict]:
    """Proses SATU harga. Maksimal satu transaksi per panggilan.
    harga = patokan pemicu; ask = harga beli di pasar; bid = harga jual di pasar
    (jika tidak diberikan, dipakai 'harga')."""
    harga_beli = ask or harga
    harga_jual = bid or harga
    transaksi = []
    if state["koin"] <= 0:
        if ts >= state["jeda_sampai"]:
            t = _beli(state, p, ts, harga, harga_beli, p.beli_awal, "BELI_AWAL")
            if t:
                state["ukuran_beli_berikut"] = p.beli_awal * p.pengali_ukuran
                transaksi.append(t)
    else:
        avg = harga_rata_rata(state)
        if harga <= avg * (1 - p.stop_loss_persen / 100):
            transaksi.append(_jual_semua(state, p, ts, harga_jual, "STOP_LOSS"))
        elif harga >= avg * (1 + p.take_profit_persen / 100):
            transaksi.append(_jual_semua(state, p, ts, harga_jual, "TAKE_PROFIT"))
        elif (state["step_dipakai"] - 1 < p.maks_step_tambahan
              and harga <= state["harga_beli_terakhir"] * (1 - p.jarak_step_persen / 100)):
            t = _beli(state, p, ts, harga, harga_beli, state["ukuran_beli_berikut"],
                      f"AVERAGING_STEP_{state['step_dipakai']}")
            if t:
                transaksi.append(t)
    # catat drawdown (turunnya nilai total dari puncak tertinggi)
    nilai = ekuitas(state, harga)
    if nilai > state["puncak_ekuitas"]:
        state["puncak_ekuitas"] = nilai
    dd = (state["puncak_ekuitas"] - nilai) / state["puncak_ekuitas"] * 100
    if dd > state["maks_drawdown_persen"]:
        state["maks_drawdown_persen"] = dd
    return transaksi


def salin_state(state: dict) -> dict:
    return copy.deepcopy(state)
