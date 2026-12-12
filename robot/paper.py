"""MODE 2 - PAPER TRADING: memakai harga LIVE Indodax tetapi saldo simulasi.
Status robot disimpan ke file JSON supaya bisa dilanjutkan setelah ditutup.
Log transaksi ditulis ke CSV. TIDAK ADA order sungguhan."""
from __future__ import annotations
import csv
import json
import os
import time
from datetime import datetime, timezone, timedelta

from .konfigurasi import Parameter, FOLDER_HASIL
from . import strategi
from .indodax import harga_sekarang

WIB = timezone(timedelta(hours=7))
KOLOM_LOG = ["waktu_wib", "waktu", "aksi", "alasan", "harga", "koin", "rupiah", "fee",
             "step", "harga_rata2", "untung_rugi", "saldo_setelah"]


def wib_detik(ts: int) -> str:
    return datetime.fromtimestamp(ts, WIB).strftime("%Y-%m-%d %H:%M:%S")


class PaperTrader:
    def __init__(self, p: Parameter, awalan: str = "paper", folder: str = FOLDER_HASIL, reset: bool = False):
        self.p = p
        self.folder = folder
        os.makedirs(folder, exist_ok=True)
        self.file_state = os.path.join(folder, f"{awalan}_state.json")
        self.file_log = os.path.join(folder, f"{awalan}_log_transaksi.csv")
        self.file_harga = os.path.join(folder, f"{awalan}_riwayat_harga.csv")
        self.riwayat_harga: list[tuple[int, float]] = []
        self.riwayat_avg: list[tuple[int, float]] = []
        self.transaksi: list[dict] = []
        self.harga_terakhir: dict | None = None
        self.error_terakhir: str | None = None
        if reset:
            self._hapus_file()
        self._muat()

    # ---------- penyimpanan ----------
    def _hapus_file(self):
        for f in (self.file_state, self.file_log, self.file_harga):
            if os.path.exists(f):
                os.remove(f)

    def _muat(self):
        if os.path.exists(self.file_state):
            with open(self.file_state, encoding="utf-8") as f:
                d = json.load(f)
            if d.get("pasangan") == self.p.pasangan:
                self.state = d["state"]
                self.riwayat_harga = [tuple(x) for x in d.get("riwayat_harga", [])]
                self.riwayat_avg = [tuple(x) for x in d.get("riwayat_avg", [])]
                self.transaksi = d.get("transaksi", [])
                return
        self.state = strategi.state_baru(self.p.saldo_awal)

    def simpan(self):
        d = {"pasangan": self.p.pasangan, "state": self.state,
             "riwayat_harga": self.riwayat_harga[-2000:], "riwayat_avg": self.riwayat_avg[-2000:],
             "transaksi": self.transaksi[-500:], "disimpan": wib_detik(int(time.time()))}
        sementara = self.file_state + ".tmp"
        with open(sementara, "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(sementara, self.file_state)

    def _tulis_log(self, t: dict):
        baru = not os.path.exists(self.file_log)
        with open(self.file_log, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=KOLOM_LOG)
            if baru:
                w.writeheader()
            w.writerow({**t, "waktu_wib": wib_detik(t["waktu"])})

    # ---------- satu putaran ----------
    def tick(self) -> list[dict]:
        """Ambil harga live lalu proses. Mengembalikan transaksi baru (jika ada)."""
        try:
            h = harga_sekarang(self.p.pasangan)
            self.error_terakhir = None
        except Exception as e:           # internet putus dsb: jangan matikan robot
            self.error_terakhir = str(e)
            return []
        ts = int(time.time())
        self.harga_terakhir = h
        baru = strategi.proses_harga(self.state, self.p, ts, h["last"], ask=h["ask"], bid=h["bid"])
        self.riwayat_harga.append((ts, h["last"]))
        self.riwayat_avg.append((ts, strategi.harga_rata_rata(self.state)))
        for t in baru:
            self.transaksi.append(t)
            self._tulis_log(t)
        baris_baru = not os.path.exists(self.file_harga)
        with open(self.file_harga, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if baris_baru:
                w.writerow(["waktu_wib", "harga_last", "harga_bid", "harga_ask", "ekuitas"])
            w.writerow([wib_detik(ts), h["last"], h["bid"], h["ask"],
                        round(strategi.ekuitas(self.state, h["last"]), 2)])
        self.simpan()
        return baru

    # ---------- ringkasan untuk tampilan ----------
    def ringkasan(self) -> dict:
        s = self.state
        harga = self.harga_terakhir["last"] if self.harga_terakhir else (
            self.riwayat_harga[-1][1] if self.riwayat_harga else 0.0)
        nilai = strategi.ekuitas(s, harga) if harga else s["saldo"]
        nilai_bersih = s["saldo"] + s["koin"] * harga * (1 - self.p.fee_jual_persen / 100)
        avg = strategi.harga_rata_rata(s)
        return {
            "harga": harga, "saldo": s["saldo"], "koin": s["koin"], "harga_rata2": avg,
            "step_dipakai": s["step_dipakai"], "step_maks": self.p.maks_step_tambahan + 1,
            "modal_posisi": s["modal_posisi"], "nilai_akun": nilai_bersih,
            "untung_rugi": nilai_bersih - s["saldo_awal"],
            "untung_rugi_persen": (nilai_bersih / s["saldo_awal"] - 1) * 100,
            "untung_rugi_posisi": (s["koin"] * harga * (1 - self.p.fee_jual_persen / 100) - s["modal_posisi"]) if s["koin"] > 0 else 0.0,
            "siklus_tp": s["siklus_tp"], "siklus_sl": s["siklus_sl"],
            "total_fee": s["total_fee"], "maks_drawdown_persen": s["maks_drawdown_persen"],
            "target": strategi.target_harga(s, self.p),
            "jeda_sampai": s["jeda_sampai"],
        }
