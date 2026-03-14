"""
ANALISIS PR JITSI MEET

"""

import requests
import time
import csv
import json
from datetime import datetime

# ── KONFIGURASI ──────────────────────────────────────────────────────────────
GITHUB_TOKEN = ""  

REPO = "jitsi/jitsi-meet"
TAHUN = "2025"
JUMLAH_SAMPEL = 71  # 10% dari 709 PR

# ── SETUP ────────────────────────────────────────────────────────────────────
headers = {"Accept": "application/vnd.github.v3+json"}
if GITHUB_TOKEN:
    headers["Authorization"] = f"token {GITHUB_TOKEN}"

def api_get(url, params=None):
    """Helper untuk GET request dengan retry."""
    for attempt in range(3):
        try:
            resp = requests.get(url, headers=headers, params=params, timeout=15)
            if resp.status_code == 403:
                reset_time = int(resp.headers.get("X-RateLimit-Reset", time.time() + 60))
                wait = max(reset_time - int(time.time()), 10)
                print(f"  [Rate limit] Tunggu {wait} detik...")
                time.sleep(wait)
                continue
            if resp.status_code == 200:
                return resp.json()
            print(f"  [Error {resp.status_code}] {url}")
            return None
        except Exception as e:
            print(f"  [Retry {attempt+1}] {e}")
            time.sleep(5)
    return None

# ── TAHAP 1: KUMPULKAN PR MERGED 2025 ────────────────────────────────────────
print("=" * 60)
print("TAHAP 1: Mengambil daftar PR merged tahun 2025...")
print("=" * 60)

semua_pr_2025 = []
page = 1

while True:
    print(f"  Memproses halaman {page}...")
    data = api_get(
        f"https://api.github.com/repos/{REPO}/pulls",
        params={"state": "closed", "per_page": 100, "page": page,
                "sort": "updated", "direction": "desc"}
    )
    
    if not data:
        break
    
    ada_pr_2025 = False
    semua_sebelum_2025 = True
    
    for pr in data:
        merged_at = pr.get("merged_at")
        if not merged_at:
            continue  # Skip PR yang di-close tanpa di-merge
        
        if merged_at.startswith(TAHUN):
            ada_pr_2025 = True
            semua_sebelum_2025 = False
            semua_pr_2025.append({
                "number": pr["number"],
                "title": pr["title"][:80],
                "merged_at": merged_at,
                "author": pr["user"]["login"],
                "url": pr["html_url"]
            })
        elif merged_at < f"{TAHUN}-01-01":
            semua_sebelum_2025 = True
    
    print(f"  -> PR 2025 terkumpul: {len(semua_pr_2025)}")
    
    # Berhenti kalau sudah masuk tahun sebelumnya
    if semua_sebelum_2025 and not ada_pr_2025:
        print("  -> Sudah melewati tahun 2025, berhenti.")
        break
    
    if len(semua_pr_2025) >= 750:  # Safety limit
        break
    
    page += 1
    time.sleep(1.5)

print(f"\nTotal PR merged 2025 ditemukan: {len(semua_pr_2025)}")

# Ambil sampel 10% (setiap interval tetap, bukan acak, agar reproducible)
if len(semua_pr_2025) > JUMLAH_SAMPEL:
    interval = len(semua_pr_2025) // JUMLAH_SAMPEL
    sampel = [semua_pr_2025[i] for i in range(0, len(semua_pr_2025), interval)][:JUMLAH_SAMPEL]
else:
    sampel = semua_pr_2025

print(f"Sampel yang akan dianalisis: {len(sampel)} PR (interval setiap {interval} PR)")

# ── TAHAP 2: CEK REVIEWS SETIAP PR ───────────────────────────────────────────
print("\n" + "=" * 60)
print("TAHAP 2: Mengecek approval dari Member/Collaborator...")
print("=" * 60)

hasil = []
pr_dengan_approval = 0
pr_tanpa_approval = 0

for i, pr in enumerate(sampel):
    nomor = pr["number"]
    print(f"  [{i+1}/{len(sampel)}] PR #{nomor}: {pr['title'][:50]}...")
    
    # Ambil data reviews
    reviews = api_get(
        f"https://api.github.com/repos/{REPO}/pulls/{nomor}/reviews"
    )
    
    # Ambil data author association untuk setiap reviewer
    ada_member_approval = False
    reviewers_member = []
    
    if reviews:
        for review in reviews:
            if review.get("state") == "APPROVED":
                assoc = review.get("author_association", "")
                login = review["user"]["login"] if review.get("user") else "unknown"
                # MEMBER, COLLABORATOR, OWNER = bagian dari tim inti
                if assoc in ["MEMBER", "COLLABORATOR", "OWNER"]:
                    ada_member_approval = True
                    reviewers_member.append(f"{login} ({assoc})")
    
    status = "✅ ADA" if ada_member_approval else "❌ TIDAK ADA"
    
    if ada_member_approval:
        pr_dengan_approval += 1
    else:
        pr_tanpa_approval += 1
    
    hasil.append({
        "No": i + 1,
        "PR Number": nomor,
        "Judul PR": pr["title"][:70],
        "Author": pr["author"],
        "Tanggal Merge": pr["merged_at"][:10],
        "Member Approval": "Ya" if ada_member_approval else "Tidak",
        "Nama Reviewer Member": ", ".join(reviewers_member) if reviewers_member else "-",
        "URL": pr["url"]
    })
    
    print(f"    -> {status} | Reviewer: {', '.join(reviewers_member) if reviewers_member else 'tidak ada'}")
    time.sleep(1)  # Hindari rate limit

# ── TAHAP 3: HITUNG HASIL ─────────────────────────────────────────────────────
print("\n" + "=" * 60)
print("TAHAP 3: HASIL ANALISIS")
print("=" * 60)

total_sampel = len(hasil)
persen_approval = (pr_dengan_approval / total_sampel) * 100

print(f"\nTotal sampel PR dianalisis  : {total_sampel} PR")
print(f"PR dengan Member approval   : {pr_dengan_approval} PR")
print(f"PR tanpa Member approval    : {pr_tanpa_approval} PR")
print(f"Persentase Member approval  : {persen_approval:.1f}%")

ringkasan = f"""
=============================================================
RINGKASAN HASIL ANALISIS PR JITSI MEET 2025
=============================================================
Populasi (total PR merged 2025)  : {len(semua_pr_2025)} PR
Jumlah sampel (10%)              : {total_sampel} PR
Metode sampling                  : Systematic sampling (interval={interval})

Hasil:
- PR dengan Member/Collaborator approval : {pr_dengan_approval} PR ({persen_approval:.1f}%)
- PR tanpa Member/Collaborator approval  : {pr_tanpa_approval} PR ({100-persen_approval:.1f}%)

Kesimpulan:
{persen_approval:.1f}% dari {total_sampel} PR sampel mendapatkan persetujuan
dari akun dengan asosiasi Member, Collaborator, atau Owner,
membuktikan adanya kepemimpinan yang terstruktur dan konsisten
dalam setiap keputusan teknis (ISO 9001:2015 Klausul 5.1).

Dianalisis pada: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
=============================================================
"""

print(ringkasan)

# ── SIMPAN HASIL ──────────────────────────────────────────────────────────────
# Simpan tabel CSV
with open("tabel_sampel_pr.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=hasil[0].keys())
    writer.writeheader()
    writer.writerows(hasil)

# Simpan ringkasan teks
with open("hasil_analisis_pr.txt", "w", encoding="utf-8") as f:
    f.write(ringkasan)
    f.write("\n\nDETAIL SAMPEL:\n")
    f.write("-" * 60 + "\n")
    for row in hasil:
        f.write(f"#{row['PR Number']} | {row['Judul PR']}\n")
        f.write(f"  Author : {row['Author']}\n")
        f.write(f"  Merged : {row['Tanggal Merge']}\n")
        f.write(f"  Approval Member: {row['Member Approval']} ({row['Nama Reviewer Member']})\n")
        f.write(f"  URL    : {row['URL']}\n\n")

print("\n✅ File tersimpan:")
print("   - tabel_sampel_pr.csv  (buka di Excel)")
print("   - hasil_analisis_pr.txt (ringkasan lengkap)")
print("\nScript selesai!")