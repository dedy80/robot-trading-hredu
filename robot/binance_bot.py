"""Robot averaging untuk BINANCE SPOT TESTNET (uang simulasi milik Binance).

Logika sama dengan robot Indodax (beli awal -> beli lagi tiap turun X% -> take profit /
stop loss + jeda), tetapi order dikirim ke Testnet. Pengaman wajib:
  1. maks_modal_usdt  : total modal satu posisi tidak boleh melewati batas ini.
  2. STOP_ROBOT.txt   : jika file ini ada di folder proyek, robot berhenti dan tidak memasang order.
  3. Filter bursa     : kuantitas dibulatkan sesuai LOT_SIZE, dicek minQty & NOTIONAL.
  4. Alamat server terkunci ke Testnet (lihat binance_testnet.py).
"""
from __future__ import annotations
import csv
import json
import os
import time
from datetime import datetime, timezone, timedelta
from decimal import Decimal

from .konfigurasi import ParameterBinance, FOLDER_HASIL, FOLDER_PROYEK
from .binance_testnet import (ErrorBinance, ambil_filter, siapkan_kuantitas,
                              format_kuantitas, bulatkan_ke_bawah)

WIB = timezone(timedelta(hours=7))
FILE_STOP = os.path.join(FOLDER_PROYEK, "STOP_ROBOT.txt")
FILE_STATE = os.path.join(FOLDER_HASIL, "state_binance_testnet.json")
FILE_LOG = os.path.join(FOLDER_HASIL, "log_binance_testnet.csv")
KOLOM_LOG = ["waktu_wib", "waktu", "aksi", "alasan", "pasangan", "harga", "koin", "usdt",
             "fee_usdt", "step", "harga_rata2", "untung_rugi_usdt", "id_order"]


def wib_detik(ts: int) -> str:
    return datetime.fromtimestamp(ts, WIB).strftime("%Y-%m-%d %H:%M:%S")


def rem_darurat_aktif(file_stop: str = FILE_STOP) -> bool:
    """True bila file STOP_ROBOT.txt ada -> robot harus berhenti aman."""
    return os.path.exists(file_stop)


def state_baru() -> dict:
    return {"koin": 0.0, "modal_posisi": 0.0, "step_dipakai": 0, "harga_beli_terakhir": 0.0,
            "ukuran_beli_berikut": 0.0, "jeda_sampai": 0, "siklus_tp": 0, "siklus_sl": 0,
            "untung_rugi_terealisasi": 0.0, "total_fee_usdt": 0.0, "jumlah_beli": 0, "jumlah_jual": 0,
            "harga_terakhir": 0.0, "pasangan": "", "diperbarui": "", "riwayat_harga": [],
            "status": "belum jalan", "catatan": ""}


def cek_batas_modal(modal_terpakai: float, order_berikut: float, maks_modal: float) -> bool:
    """True jika order berikut MASIH muat dalam batas modal maksimal."""
    return modal_terpakai + order_berikut <= maks_modal + 1e-9


class RobotBinanceTestnet:
    def __init__(self, klien, p: ParameterBinance, file_state: str = FILE_STATE,
                 file_log: str = FILE_LOG, file_stop: str = FILE_STOP, reset: bool = False,
                 cetak=print):
        self.k = klien
        self.p = p
        self.file_state, self.file_log, self.file_stop = file_state, file_log, file_stop
        self.cetak = cetak
        os.makedirs(os.path.dirname(self.file_state), exist_ok=True)
        self.filt = ambil_filter(self.k.exchange_info(p.pasangan))
        if self.filt["status"] != "TRADING":
            raise ErrorBinance(f"Pasangan {p.pasangan} tidak sedang TRADING di Testnet.")
        if reset and os.path.exists(self.file_state):
            os.remove(self.file_state)
        self.state = state_baru()
        if os.path.exists(self.file_state):
            with open(self.file_state, encoding="utf-8") as f:
                lama = json.load(f)
            if lama.get("pasangan") == p.pasangan:
                self.state.update(lama)
        self.state["pasangan"] = p.pasangan

    # ---------- penyimpanan ----------
    def simpan(self):
        self.state["diperbarui"] = wib_detik(int(time.time()))
        self.state["riwayat_harga"] = self.state["riwayat_harga"][-500:]
        sementara = self.file_state + ".tmp"
        with open(sementara, "w", encoding="utf-8") as f:
            json.dump(self.state, f)
        os.replace(sementara, self.file_state)

    def _log(self, t: dict):
        baru = not os.path.exists(self.file_log)
        with open(self.file_log, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=KOLOM_LOG)
            if baru:
                w.writeheader()
            w.writerow({**t, "waktu_wib": wib_detik(t["waktu"])})

    # ---------- eksekusi order ----------
    def _ringkas_fill(self, resp: dict) -> tuple[float, float, float]:
        """Dari respons order: (koin bersih, usdt, fee_usdt). Fee dalam koin dikurangkan dari kuantitas."""
        base, quote = self.filt["base"], self.filt["quote"]
        koin = float(resp.get("executedQty", 0))
        usdt = float(resp.get("cummulativeQuoteQty", 0))
        fee_usdt = 0.0
        harga_rata = usdt / koin if koin else 0.0
        for fl in resp.get("fills", []):
            kom, aset = float(fl.get("commission", 0)), fl.get("commissionAsset")
            if aset == base:
                koin -= kom
                fee_usdt += kom * float(fl.get("price", harga_rata))
            elif aset == quote:
                fee_usdt += kom
            # fee dalam aset lain (mis. BNB) tidak bisa dikonversi di sini; diabaikan
        return koin, usdt, fee_usdt

    def _beli(self, harga: float, usdt: float, alasan: str) -> dict | None:
        s = self.state
        if not cek_batas_modal(s["modal_posisi"], usdt, self.p.maks_modal_usdt):
            self._catat(f"Beli DITOLAK: batas modal maksimal {self.p.maks_modal_usdt:,.2f} USDT akan terlewati "
                        f"(terpakai {s['modal_posisi']:,.2f} + order {usdt:,.2f}).")
            return None
        qty, alasan_tolak = siapkan_kuantitas(usdt / harga, harga, self.filt)
        if qty is None:
            self._catat(f"Beli DITOLAK oleh filter bursa: {alasan_tolak}.")
            return None
        saldo_usdt = float(self.k.saldo_bebas(self.filt["quote"]))
        if saldo_usdt < usdt * 1.002:
            self._catat(f"Beli DITOLAK: saldo {self.filt['quote']} Testnet ({saldo_usdt:,.2f}) kurang.")
            return None
        resp = self.k.order_market(self.p.pasangan, "BUY", format_kuantitas(qty, self.filt["step_size"]))
        koin, biaya, fee = self._ringkas_fill(resp)
        if koin <= 0:
            self._catat("Order beli tidak terisi.")
            return None
        s["koin"] += koin
        s["modal_posisi"] += biaya
        s["step_dipakai"] += 1
        s["harga_beli_terakhir"] = harga
        s["ukuran_beli_berikut"] = usdt * self.p.pengali_ukuran
        s["total_fee_usdt"] += fee
        s["jumlah_beli"] += 1
        t = {"waktu": int(time.time()), "aksi": "BELI", "alasan": alasan, "pasangan": self.p.pasangan,
             "harga": biaya / koin if koin else harga, "koin": koin, "usdt": biaya, "fee_usdt": fee,
             "step": s["step_dipakai"], "harga_rata2": s["modal_posisi"] / s["koin"],
             "untung_rugi_usdt": 0.0, "id_order": resp.get("orderId")}
        self._log(t)
        return t

    def _jual_semua(self, harga: float, alasan: str) -> dict | None:
        s = self.state
        bebas = self.k.saldo_bebas(self.filt["base"])
        jual = min(Decimal(str(s["koin"])), bebas)
        qty, alasan_tolak = siapkan_kuantitas(jual, harga, self.filt)
        if qty is None:
            self._catat(f"Sisa koin terlalu kecil untuk dijual ({alasan_tolak}); posisi dianggap selesai (debu).")
            self._tutup_posisi(alasan, 0.0, 0.0)   # tidak ada order; untung/rugi tidak bisa dihitung
            return None
        resp = self.k.order_market(self.p.pasangan, "SELL", format_kuantitas(qty, self.filt["step_size"]))
        koin_jual, usdt, fee = self._ringkas_fill(resp)
        koin_jual = float(resp.get("executedQty", 0))
        # bagian modal yang terjual (jika sisa debu, hitung proporsional)
        porsi = min(1.0, koin_jual / s["koin"]) if s["koin"] > 0 else 1.0
        modal_terjual = s["modal_posisi"] * porsi
        usdt_bersih = usdt - sum(float(f["commission"]) for f in resp.get("fills", [])
                                 if f.get("commissionAsset") == self.filt["quote"])
        untung = usdt_bersih - modal_terjual
        avg = s["modal_posisi"] / s["koin"] if s["koin"] else 0.0
        step = s["step_dipakai"]
        t = {"waktu": int(time.time()), "aksi": "JUAL", "alasan": alasan, "pasangan": self.p.pasangan,
             "harga": usdt / koin_jual if koin_jual else harga, "koin": koin_jual, "usdt": usdt_bersih,
             "fee_usdt": fee, "step": step, "harga_rata2": avg, "untung_rugi_usdt": untung,
             "id_order": resp.get("orderId")}
        s["total_fee_usdt"] += fee
        s["jumlah_jual"] += 1
        self._tutup_posisi(alasan, untung, fee)
        self._log(t)
        return t

    def _tutup_posisi(self, alasan: str, untung: float, fee: float):
        s = self.state
        s["untung_rugi_terealisasi"] += untung
        s["koin"], s["modal_posisi"], s["step_dipakai"] = 0.0, 0.0, 0
        s["harga_beli_terakhir"] = 0.0
        if alasan == "TAKE_PROFIT":
            s["siklus_tp"] += 1
        else:
            s["siklus_sl"] += 1
            s["jeda_sampai"] = int(time.time() + self.p.jeda_setelah_stop_loss_jam * 3600)

    def _catat(self, teks: str):
        self.state["catatan"] = teks
        self.cetak("   ! " + teks)

    # ---------- satu putaran ----------
    def tick(self) -> list[dict]:
        """Satu putaran keputusan. Mengembalikan daftar transaksi baru.
        Jika rem darurat aktif: tidak memasang order apa pun."""
        s, p = self.state, self.p
        if rem_darurat_aktif(self.file_stop):
            s["status"] = "BERHENTI (rem darurat STOP_ROBOT.txt)"
            self.simpan()
            return []
        harga = self.k.ticker_price(p.pasangan)
        s["harga_terakhir"] = harga
        s["riwayat_harga"].append([int(time.time()), harga])
        s["status"] = "berjalan"
        hasil = []
        t = None
        if s["koin"] <= 0:
            if time.time() >= s["jeda_sampai"]:
                t = self._beli(harga, p.beli_awal_usdt, "BELI_AWAL")
                if t:
                    s["ukuran_beli_berikut"] = p.beli_awal_usdt * p.pengali_ukuran
            else:
                s["status"] = f"jeda setelah stop loss sampai {wib_detik(int(s['jeda_sampai']))} WIB"
        else:
            avg = s["modal_posisi"] / s["koin"]
            if harga <= avg * (1 - p.stop_loss_persen / 100):
                t = self._jual_semua(harga, "STOP_LOSS")
            elif harga >= avg * (1 + p.take_profit_persen / 100):
                t = self._jual_semua(harga, "TAKE_PROFIT")
            elif (s["step_dipakai"] - 1 < p.maks_step_tambahan
                  and harga <= s["harga_beli_terakhir"] * (1 - p.jarak_step_persen / 100)):
                t = self._beli(harga, s["ukuran_beli_berikut"], f"AVERAGING_STEP_{s['step_dipakai']}")
        if t:
            hasil.append(t)
        self.simpan()
        return hasil

    def ringkasan(self) -> dict:
        s = self.state
        avg = s["modal_posisi"] / s["koin"] if s["koin"] > 0 else 0.0
        h = s["harga_terakhir"]
        return {"harga": h, "harga_rata2": avg, "step_dipakai": s["step_dipakai"],
                "step_maks": self.p.maks_step_tambahan + 1, "koin": s["koin"],
                "modal_terpakai": s["modal_posisi"], "maks_modal": self.p.maks_modal_usdt,
                "untung_rugi_posisi": s["koin"] * h - s["modal_posisi"] if s["koin"] > 0 else 0.0,
                "untung_rugi_terealisasi": s["untung_rugi_terealisasi"],
                "siklus_tp": s["siklus_tp"], "siklus_sl": s["siklus_sl"], "fee": s["total_fee_usdt"]}
