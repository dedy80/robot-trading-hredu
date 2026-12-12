"""Membaca config.ini menjadi objek Parameter yang mudah dipakai."""
from __future__ import annotations
import configparser
import os
from dataclasses import dataclass, asdict, replace

FOLDER_PROYEK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE_CONFIG = os.path.join(FOLDER_PROYEK, "config.ini")
FOLDER_DATA = os.path.join(FOLDER_PROYEK, "data")
FOLDER_HASIL = os.path.join(FOLDER_PROYEK, "hasil")


@dataclass
class Parameter:
    """Semua angka pengaturan robot. Nilai awal = nilai aman untuk belajar."""
    pasangan: str = "btcidr"
    saldo_awal: float = 10_000_000
    beli_awal: float = 500_000
    jarak_step_persen: float = 2.0
    pengali_ukuran: float = 1.0
    maks_step_tambahan: int = 5
    take_profit_persen: float = 1.5
    stop_loss_persen: float = 8.0
    jeda_setelah_stop_loss_jam: float = 24
    fee_beli_persen: float = 0.2111
    fee_jual_persen: float = 0.4211
    min_order: float = 25_000
    lama_hari: int = 365
    interval_menit: int = 60
    interval_detik: int = 30

    def salin(self, **ubah) -> "Parameter":
        return replace(self, **ubah)

    def sebagai_dict(self) -> dict:
        return asdict(self)

    # ---- ringkasan rencana (untuk dijelaskan di kelas) ----
    def modal_maksimal(self) -> float:
        """Total Rupiah yang terpakai jika SEMUA step terpakai."""
        total, ukuran = 0.0, self.beli_awal
        for _ in range(self.maks_step_tambahan + 1):
            total += ukuran
            ukuran *= self.pengali_ukuran
        return total

    def validasi(self) -> list[str]:
        """Mengembalikan daftar peringatan dalam Bahasa Indonesia."""
        p = []
        if self.pasangan.strip() == "":
            p.append("Pasangan koin kosong.")
        if self.saldo_awal <= 0:
            p.append("Saldo awal harus lebih dari 0.")
        if self.beli_awal < self.min_order:
            p.append(f"Beli awal (Rp{self.beli_awal:,.0f}) di bawah order minimum "
                     f"(Rp{self.min_order:,.0f}).")
        if self.jarak_step_persen <= 0:
            p.append("Jarak step harus lebih dari 0%.")
        if self.take_profit_persen <= 0:
            p.append("Take profit harus lebih dari 0%.")
        if self.stop_loss_persen <= 0:
            p.append("Stop loss harus lebih dari 0% (batas rugi WAJIB ada).")
        if self.maks_step_tambahan < 0:
            p.append("Maks step tambahan tidak boleh negatif.")
        if self.pengali_ukuran < 1:
            p.append("Pengali ukuran sebaiknya minimal 1.0.")
        if self.modal_maksimal() > self.saldo_awal:
            p.append(f"Modal maksimal yang dibutuhkan (Rp{self.modal_maksimal():,.0f}) "
                     f"lebih besar dari saldo (Rp{self.saldo_awal:,.0f}); "
                     "step terakhir mungkin tidak bisa dibeli.")
        if self.pengali_ukuran > 1.3:
            p.append("Pengali ukuran > 1,3 itu berisiko tinggi (ukuran beli membesar saat harga turun).")
        if self.take_profit_persen <= self.fee_beli_persen + self.fee_jual_persen:
            p.append("Take profit lebih kecil dari total fee beli+jual; hasil bersih bisa rugi.")
        return p


def _angka(teks: str):
    teks = teks.strip()
    try:
        return int(teks)
    except ValueError:
        return float(teks)


def muat_parameter(file_config: str = FILE_CONFIG) -> Parameter:
    """Baca config.ini. Jika ada angka yang salah ketik, beri pesan jelas."""
    cfg = configparser.ConfigParser(inline_comment_prefixes=None)
    if not os.path.exists(file_config):
        raise FileNotFoundError(f"File konfigurasi tidak ditemukan: {file_config}")
    cfg.read(file_config, encoding="utf-8")
    p = Parameter()
    peta = {
        "umum": ["pasangan", "saldo_awal"],
        "strategi": ["beli_awal", "jarak_step_persen", "pengali_ukuran",
                     "maks_step_tambahan", "take_profit_persen",
                     "stop_loss_persen", "jeda_setelah_stop_loss_jam"],
        "biaya": ["fee_beli_persen", "fee_jual_persen", "min_order"],
        "backtest": ["lama_hari", "interval_menit"],
        "paper": ["interval_detik"],
    }
    for bagian, kunci_list in peta.items():
        for kunci in kunci_list:
            if cfg.has_option(bagian, kunci):
                mentah = cfg.get(bagian, kunci).strip().replace(",", ".")
                try:
                    if kunci == "pasangan":
                        nilai = mentah.lower().replace("_", "").replace("/", "")
                    else:
                        nilai = _angka(mentah)
                except ValueError:
                    raise ValueError(f"Isi config.ini tidak valid: [{bagian}] {kunci} = {mentah!r}. "
                                     "Gunakan angka saja, contoh 2.5 (pakai titik).")
                if kunci in ("maks_step_tambahan", "lama_hari", "interval_menit", "interval_detik"):
                    nilai = int(nilai)
                setattr(p, kunci, nilai)
    return p


# ======================================================================
#  Parameter khusus BINANCE SPOT TESTNET
# ======================================================================
@dataclass
class ParameterBinance:
    pasangan: str = "BTCUSDT"
    beli_awal_usdt: float = 25.0
    jarak_step_persen: float = 2.0
    pengali_ukuran: float = 1.0
    maks_step_tambahan: int = 5
    maks_modal_usdt: float = 150.0
    take_profit_persen: float = 1.5
    stop_loss_persen: float = 8.0
    jeda_setelah_stop_loss_jam: float = 24
    interval_detik: int = 30

    def salin(self, **ubah) -> "ParameterBinance":
        return replace(self, **ubah)

    def modal_rencana(self) -> float:
        """Total USDT jika semua step terpakai."""
        total, ukuran = 0.0, self.beli_awal_usdt
        for _ in range(self.maks_step_tambahan + 1):
            total += ukuran
            ukuran *= self.pengali_ukuran
        return total

    def validasi(self) -> list[str]:
        p = []
        if not self.pasangan.strip():
            p.append("Pasangan kosong.")
        if self.beli_awal_usdt <= 0:
            p.append("beli_awal_usdt harus lebih dari 0.")
        if self.jarak_step_persen <= 0:
            p.append("jarak_step_persen harus lebih dari 0.")
        if self.take_profit_persen <= 0:
            p.append("take_profit_persen harus lebih dari 0.")
        if self.stop_loss_persen <= 0:
            p.append("stop_loss_persen harus lebih dari 0 (batas rugi WAJIB ada).")
        if self.maks_step_tambahan < 0:
            p.append("maks_step_tambahan tidak boleh negatif.")
        if self.pengali_ukuran < 1:
            p.append("pengali_ukuran sebaiknya minimal 1.0.")
        if self.maks_modal_usdt <= 0:
            p.append("maks_modal_usdt harus lebih dari 0 (pengaman modal WAJIB ada).")
        elif self.modal_rencana() > self.maks_modal_usdt:
            p.append(f"Rencana modal semua step ({self.modal_rencana():,.2f} USDT) lebih besar dari "
                     f"maks_modal_usdt ({self.maks_modal_usdt:,.2f}); step terakhir akan ditolak oleh pengaman.")
        if self.interval_detik < 5:
            p.append("interval_detik minimal 5 detik.")
        return p


def muat_parameter_binance(file_config: str = FILE_CONFIG) -> ParameterBinance:
    cfg = configparser.ConfigParser(inline_comment_prefixes=None)
    if not os.path.exists(file_config):
        raise FileNotFoundError(f"File konfigurasi tidak ditemukan: {file_config}")
    cfg.read(file_config, encoding="utf-8")
    p = ParameterBinance()
    if not cfg.has_section("binance_testnet"):
        return p
    for kunci in ("pasangan", "beli_awal_usdt", "jarak_step_persen", "pengali_ukuran",
                  "maks_step_tambahan", "maks_modal_usdt", "take_profit_persen",
                  "stop_loss_persen", "jeda_setelah_stop_loss_jam", "interval_detik"):
        if cfg.has_option("binance_testnet", kunci):
            mentah = cfg.get("binance_testnet", kunci).strip().replace(",", ".")
            try:
                if kunci == "pasangan":
                    nilai = mentah.upper().replace("/", "").replace("_", "").replace("-", "")
                else:
                    nilai = _angka(mentah)
            except ValueError:
                raise ValueError(f"Isi config.ini tidak valid: [binance_testnet] {kunci} = {mentah!r}. "
                                 "Gunakan angka saja, contoh 2.5 (pakai titik).")
            if kunci in ("maks_step_tambahan", "interval_detik"):
                nilai = int(nilai)
            setattr(p, kunci, nilai)
    return p


# ======================================================================
#  Parameter ASISTEN ANALISIS AI (hanya menganalisis; tidak memasang order)
# ======================================================================
@dataclass
class ParameterAI:
    base_url: str = "https://router.classai.id/v1"
    model: str = "deepseek-v4.1-flash"
    aktif: bool = True


def muat_parameter_ai(file_config: str = FILE_CONFIG) -> ParameterAI:
    """Baca bagian [asisten_ai] di config.ini. Jika tidak ada, pakai nilai bawaan."""
    cfg = configparser.ConfigParser(inline_comment_prefixes=None)
    if not os.path.exists(file_config):
        raise FileNotFoundError(f"File konfigurasi tidak ditemukan: {file_config}")
    cfg.read(file_config, encoding="utf-8")
    p = ParameterAI()
    if not cfg.has_section("asisten_ai"):
        return p
    if cfg.has_option("asisten_ai", "base_url"):
        nilai = cfg.get("asisten_ai", "base_url").strip().rstrip("/")
        if nilai:
            p.base_url = nilai
    if cfg.has_option("asisten_ai", "model"):
        nilai = cfg.get("asisten_ai", "model").strip()
        if nilai:
            p.model = nilai
    if cfg.has_option("asisten_ai", "aktif"):
        mentah = cfg.get("asisten_ai", "aktif").strip().lower()
        if mentah in ("true", "1", "ya", "yes", "on"):
            p.aktif = True
        elif mentah in ("false", "0", "tidak", "no", "off"):
            p.aktif = False
        else:
            raise ValueError(f"Isi config.ini tidak valid: [asisten_ai] aktif = {mentah!r}. Gunakan true atau false.")
    return p
