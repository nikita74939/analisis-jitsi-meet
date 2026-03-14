"""
ANALISIS CI/CD FIRST-PASS SUCCESS RATE - JITSI MEET
Tujuan: Menghitung berapa persen PR yang lulus CI/CD pada percobaan pertama (ISO 9001:2015 Klausul 8.1 & 9.1)
"""

import requests
import time
import csv
from datetime import datetime

# ── KONFIGURASI ──────────────────────────────────────────────────────────────
GITHUB_TOKEN = "" # Gunakan token Anda
REPO = "jitsi/jitsi-meet"
TAHUN = "2025"
JUMLAH_SAMPEL = 71  # Konsisten dengan sampel sebelumnya

headers = {"Accept": "application/vnd.github.v3+json"}
if GITHUB_TOKEN:
    headers["Authorization"] = f"token {GITHUB_TOKEN}"

def api_get(url, params=None):
    for attempt in range(3):
        try:
            resp = requests.get(url, headers=headers, params=params, timeout=15)
            if resp.status_code == 403:
                reset_time = int(resp.headers.get("X-RateLimit-Reset", time.time() + 60))
                time.sleep(max(reset_time - int(time.time()), 10))
                continue
            return resp.json() if resp.status_code == 200 else None
        except:
            time.sleep(5)
    return None

# ── TAHAP 1: AMBIL SAMPEL PR MERGED 2025 ─────────────────────────────────────
print("Mencari PR merged tahun 2025...")
semua_pr = []
page = 1
while len(semua_pr) < 500: # Ambil pool cukup besar untuk sampling
    data = api_get(f"https://api.github.com/repos/{REPO}/pulls", 
                   params={"state": "closed", "per_page": 100, "page": page})
    if not data: break
    for pr in data:
        if pr.get("merged_at") and pr["merged_at"].startswith(TAHUN):
            semua_pr.append(pr)
    if data[-1]["updated_at"] < f"{TAHUN}-01-01": break
    page += 1

# Systematic Sampling
interval = len(semua_pr) // JUMLAH_SAMPEL
sampel = [semua_pr[i] for i in range(0, len(semua_pr), interval)][:JUMLAH_SAMPEL]

# ── TAHAP 2: ANALISIS CI/CD (FIRST-PASS VS RE-RUN) ───────────────────────────
print(f"\nMenganalisis CI/CD untuk {len(sampel)} PR sampel...")
hasil_ci = []
first_pass_count = 0

for i, pr in enumerate(sampel):
    sha = pr["head"]["sha"]
    nomor = pr["number"]
    
    # Ambil data workflow runs untuk commit ini
    runs_data = api_get(f"https://api.github.com/repos/{REPO}/actions/runs", params={"head_sha": sha})
    
    is_first_pass = True
    total_attempts = 0
    max_attempt_found = 1
    
    if runs_data and runs_data.get("workflow_runs"):
        runs = runs_data["workflow_runs"]
        for run in runs:
            attempt = run.get("run_attempt", 1)
            if attempt > max_attempt_found:
                max_attempt_found = attempt
            
            # Jika ada run yang gagal atau butuh re-run
            if attempt > 1:
                is_first_pass = False
    else:
        # Jika data tidak ditemukan, kita asumsikan pass (karena PR sudah di-merge)
        # tapi tandai sebagai "Unknown" jika perlu. Di sini kita anggap first-pass.
        max_attempt_found = 1

    if is_first_pass:
        first_pass_count += 1
        status_teks = "First-Pass"
    else:
        status_teks = f"Re-run detected (Attempt #{max_attempt_found})"

    hasil_ci.append({
        "PR": nomor,
        "Status CI": status_teks,
        "Max Attempt": max_attempt_found,
        "URL": pr["html_url"]
    })
    print(f"  [{i+1}/{JUMLAH_SAMPEL}] PR #{nomor}: {status_teks}")
    time.sleep(0.5)

# ── TAHAP 3: HITUNG PERSENTASE & SIMPAN ──────────────────────────────────────
success_rate = (first_pass_count / len(sampel)) * 100

ringkasan = f"""
=============================================================
ANALISIS FIRST-PASS BUILD SUCCESS RATE (CI/CD)
=============================================================
Total Sampel PR    : {len(sampel)} PR
First-Pass Success : {first_pass_count} PR
Butuh Re-run       : {len(sampel) - first_pass_count} PR

ESTIMASI SUCCESS RATE: {success_rate:.1f}%
=============================================================
Kaitan ISO 9001:2015:
- Klausul 8.1 (Perencanaan & Pengendalian Operasional)
- Klausul 9.1 (Pemantauan, Pengukuran, Analisis & Evaluasi)
=============================================================
"""
print(ringkasan)

# Simpan ke CSV
with open("analisis_ci_cicd.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=hasil_ci[0].keys())
    writer.writeheader()
    writer.writerows(hasil_ci)

print("Selesai! Data detail disimpan di 'analisis_ci_cicd.csv'")