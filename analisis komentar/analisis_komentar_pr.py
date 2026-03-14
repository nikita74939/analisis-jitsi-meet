"""
SCRIPT ANALISIS KOMENTAR PR JITSI MEET (v2 - Fixed)
"""

import requests
import time
from datetime import datetime

GITHUB_TOKEN = "" 
REPO = "jitsi/jitsi-meet"
JUMLAH_PR_SAMPEL = 30

KATA_KUNCI_KEPUTUSAN = [
    "lgtm", "looks good", "approved", "ship it",
    "fixed", "done", "resolved", "addressed", "updated",
    "will fix", "will update", "will change",
    "won't fix", "wont fix", "closing", "not needed",
    "please change", "please update", "needs to", "should be",
    "can you", "could you",
    "decided", "agreed", "conclusion", "we will", "let's go with",
    "going with", "merging", "ready to merge",
]

headers = {"Accept": "application/vnd.github.v3+json"}
if GITHUB_TOKEN:
    headers["Authorization"] = f"token {GITHUB_TOKEN}"

def api_get(url, params=None):
    for attempt in range(3):
        try:
            resp = requests.get(url, headers=headers, params=params, timeout=15)
            if resp.status_code == 403:
                reset = int(resp.headers.get("X-RateLimit-Reset", time.time() + 60))
                wait = max(reset - int(time.time()), 10)
                print(f"  [Rate limit] Tunggu {wait}s...")
                time.sleep(wait)
                continue
            if resp.status_code == 200:
                return resp.json()
            print(f"  [HTTP {resp.status_code}]")
            return None
        except Exception as e:
            print(f"  [Retry {attempt+1}] {e}")
            time.sleep(5)
    return None

def mengandung_keputusan(teks):
    teks_lower = teks.lower()
    kata_ditemukan = [k for k in KATA_KUNCI_KEPUTUSAN if k.lower() in teks_lower]
    return len(kata_ditemukan) > 0, kata_ditemukan

# ── AMBIL PR MERGED 2025 (tanpa filter komentar) ─────────────────────────────
print("=" * 60)
print("Mengambil PR merged 2025...")
print("=" * 60)

pr_list = []
page = 1

while len(pr_list) < 300:
    data = api_get(
        f"https://api.github.com/repos/{REPO}/pulls",
        params={"state": "closed", "per_page": 100, "page": page,
                "sort": "updated", "direction": "desc"}
    )
    if not data:
        print("  Tidak ada data, berhenti.")
        break

    masuk = 0
    lewat_2025 = False
    for pr in data:
        merged_at = pr.get("merged_at", "")
        if not merged_at:
            continue
        if merged_at.startswith("2025"):
            pr_list.append({
                "number": pr["number"],
                "title": pr["title"][:70],
                "merged_at": merged_at[:10],
                "url": pr["html_url"]
            })
            masuk += 1
        elif merged_at < "2025-01-01":
            lewat_2025 = True

    print(f"  Page {page}: +{masuk} PR 2025 | Total = {len(pr_list)}")

    if lewat_2025:
        print("  Sudah melewati 2025, berhenti.")
        break

    page += 1
    time.sleep(1.2)

print(f"\nTotal PR merged 2025: {len(pr_list)}")

# Systematic sampling
if len(pr_list) >= JUMLAH_PR_SAMPEL:
    interval = len(pr_list) // JUMLAH_PR_SAMPEL
    sampel = [pr_list[i] for i in range(0, len(pr_list), interval)][:JUMLAH_PR_SAMPEL]
else:
    sampel = pr_list

print(f"Sampel: {len(sampel)} PR (interval {interval})\n")

# ── ANALISIS KOMENTAR ─────────────────────────────────────────────────────────
print("=" * 60)
print("Menganalisis komentar...")
print("=" * 60)

hasil = []
total_komentar = 0
komentar_dengan_keputusan = 0
pr_dengan_keputusan = 0

for i, pr in enumerate(sampel):
    nomor = pr["number"]
    print(f"[{i+1}/{len(sampel)}] PR #{nomor}: {pr['title'][:45]}...", end=" ")

    # Ambil review comments
    rc = api_get(f"https://api.github.com/repos/{REPO}/pulls/{nomor}/comments",
                 params={"per_page": 100}) or []
    time.sleep(0.8)

    # Ambil issue comments
    ic = api_get(f"https://api.github.com/repos/{REPO}/issues/{nomor}/comments",
                 params={"per_page": 100}) or []
    time.sleep(0.8)

    semua = rc + ic
    pr_ada = False
    jumlah_keputusan = 0

    for komen in semua:
        teks = komen.get("body", "")
        if not teks.strip():
            continue
        total_komentar += 1
        ada, kata = mengandung_keputusan(teks)
        if ada:
            komentar_dengan_keputusan += 1
            pr_ada = True
            jumlah_keputusan += 1

    if pr_ada:
        pr_dengan_keputusan += 1

    print(f"| {len(semua)} komentar, {jumlah_keputusan} keputusan {'✅' if pr_ada else '—'}")

    hasil.append({
        "PR": nomor,
        "Judul": pr["title"][:60],
        "Tanggal": pr["merged_at"],
        "Total Komentar": len(semua),
        "Komentar Keputusan": jumlah_keputusan,
        "Ada Keputusan": "Ya" if pr_ada else "Tidak",
    })

# ── HASIL ─────────────────────────────────────────────────────────────────────
persen_komen = (komentar_dengan_keputusan / total_komentar * 100) if total_komentar else 0
persen_pr    = (pr_dengan_keputusan / len(sampel) * 100) if sampel else 0

ringkasan = f"""
=============================================================
RINGKASAN ANALISIS KOMENTAR — KLAUSUL 7.4 KOMUNIKASI
=============================================================
Populasi PR merged 2025        : {len(pr_list)} PR
Sampel dianalisis              : {len(sampel)} PR (systematic, interval={interval})
Total komentar ditemukan       : {total_komentar} komentar
Komentar berisi keputusan      : {komentar_dengan_keputusan} ({persen_komen:.1f}%)
PR yang ada keputusan terdok.  : {pr_dengan_keputusan} dari {len(sampel)} ({persen_pr:.1f}%)

Dianalisis pada: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
=============================================================

DETAIL PER PR:
"""

for r in hasil:
    ringkasan += f"#{r['PR']} | {r['Judul']}\n"
    ringkasan += f"  Tanggal : {r['Tanggal']} | Komentar: {r['Total Komentar']} | Keputusan: {r['Komentar Keputusan']} | {r['Ada Keputusan']}\n\n"

print("\n" + ringkasan)

with open("hasil_analisis_komentar.txt", "w", encoding="utf-8") as f:
    f.write(ringkasan)

print("✅ Tersimpan: hasil_analisis_komentar.txt")