"""Menjalankan SEMUA uji otomatis (logika Indodax, Binance Testnet, Asisten Analisis AI, Simulasi Live Web App, dan - opsional - koneksi publik).
Jalankan:  python tes/jalankan_semua_tes.py [--tanpa-internet]"""
import os, subprocess, sys
folder = os.path.dirname(os.path.abspath(__file__))
daftar = ["tes_strategi.py", "tes_binance_testnet.py", "tes_analisis_ai.py", "tes_simulasi_live_web.py", "tes_streamlit_apptest.py"]
if "--tanpa-internet" not in sys.argv:
    daftar.append("tes_koneksi_publik_binance.py")
gagal = 0
for nama in daftar:
    print(f"=== {nama} ===")
    r = subprocess.run([sys.executable, os.path.join(folder, nama)])
    gagal += r.returncode != 0
print("\nSEMUA TES LULUS" if not gagal else f"\n{gagal} berkas tes GAGAL")
sys.exit(1 if gagal else 0)
