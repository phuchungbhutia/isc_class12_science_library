#!/usr/bin/env python3
"""
Step 7: Ingestion and Verification of CISCE Pupil Performance Analysis
Creates directory structure, registers document records into SQLite,
and computes SHA-256 hashes for placed PDFs.
"""

import hashlib
import os
import sqlite3
import time

BASE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "isc_class12_science_library")
# ^ absolute (was CWD-relative "./...": every stage crashed when launched outside the repo root)
DB_PATH = os.path.join(BASE_DIR, "00_manifests", "library_database.sqlite")

SUBJECTS = {
    "860": "mathematics",
    "861": "physics",
    "862": "chemistry",
    "863": "biology",
    "868": "computer_science",
    "801": "english_language"
}

# Principal recent analysis cycles released by CISCE RDCD
RECENT_CYCLES = [2023, 2024, 2025]
# Site search (2026-12-10) shows ISC pupil-performance pages exist only for
# 2018 and 2026; the 2023-25 pages do not exist on cisce.org (their slots
# hold saved HTML error pages — see troubleshoot.md 5.1). The 2018 reports
# were downloaded from cisce.org/analysis-of-pupil-performance-isc-2018/
# and registered as correctly-labelled 2018 rows, never under 2023-25 years.
ARCHIVE_CYCLES = [2018]
PUPIL_CYCLES = RECENT_CYCLES + ARCHIVE_CYCLES
# Live 2018 report files (analysis-of-pupil-performance-isc-2018 page,
# /wp-content/uploads/2025/03/<Subject>.pdf; mapping byte-verified 2026-12-10).
PUPIL_2018_URLS = {
    "801": "https://cisce.org/wp-content/uploads/2025/03/English-1-1.pdf",
    "860": "https://cisce.org/wp-content/uploads/2025/03/Mathematics-1.pdf",
    "861": "https://cisce.org/wp-content/uploads/2025/03/Physics.pdf",
    "862": "https://cisce.org/wp-content/uploads/2025/03/Chemistry.pdf",
    "863": "https://cisce.org/wp-content/uploads/2025/03/Biology.pdf",
    "868": "https://cisce.org/wp-content/uploads/2025/03/Computer-Science.pdf",
}

def compute_sha256(filepath: str) -> str:
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()

def _has_pdf_header(filepath: str) -> bool:
    # A >1KB saved HTML error page must never be recorded as "verified"
    # (same bug class fixed in ingest_step5_specimens.py local intake).
    try:
        with open(filepath, "rb") as f:
            return f.read(5).startswith(b"%PDF-")
    except OSError:
        return False

def run_step7():
    print("[STEP 7] Initializing Pupil Performance Analysis Repository...")
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    total_registered = 0
    verified_count = 0

    for code, name in SUBJECTS.items():
        subject_dir = os.path.join(BASE_DIR, "04_pupil_performance_analysis", f"{code}_{name}")
        os.makedirs(subject_dir, exist_ok=True)

        for year in PUPIL_CYCLES:
            doc_id = f"DOC-APP-{year}-{code}"
            filename = f"ISC_{year}_Pupil_Performance_Analysis_{name.capitalize()}_{code}.pdf"
            file_path = os.path.join(subject_dir, filename)
            source_url = (
                PUPIL_2018_URLS[code]
                if year == 2018
                else "https://cisce.org/analysis-of-pupil-performance-isc/"
            )
            # Repo-relative '/' path (absolute Windows paths break Linux CI).
            stored_path = (
                f"./isc_class12_science_library/04_pupil_performance_analysis/"
                f"{code}_{name}/{filename}"
            )

            file_ok = (
                os.path.exists(file_path)
                and os.path.getsize(file_path) > 1000
                and _has_pdf_header(file_path)
            )

            if file_ok:
                sha256_hash = compute_sha256(file_path)
                file_size = os.path.getsize(file_path)
                status = "verified"
                notes = f"Verified CISCE RDCD pupil performance report for {year}."
                verified_count += 1
            elif os.path.exists(file_path):
                # Saved HTML error page, not a report (troubleshoot.md 5.1).
                sha256_hash = compute_sha256(file_path)
                file_size = os.path.getsize(file_path)
                status = "inaccessible"
                notes = "On-disk file is not a PDF (saved HTML error page); awaiting the real report."
            else:
                sha256_hash = None
                file_size = 0
                status = "unverified"
                notes = f"Awaiting file placement. Path: {file_path}"

            cur.execute("""
                INSERT OR REPLACE INTO documents 
                (document_id, title, board, examination, class, stream, subject, subject_code,
                 year, document_type, solved_status, source_tier, source_url, file_path,
                 sha256, file_size_bytes, mime_type, download_date, verification_status, notes)
                VALUES (?, ?, 'CISCE', 'ISC', 'XII', 'Science', ?, ?, ?, 'pupil_performance',
                        'solved', 'Tier 1', ?,
                        ?, ?, ?, 'application/pdf', ?, ?, ?)
            """, (
                doc_id,
                f"ISC Class XII {name.replace('_', ' ').title()} Pupil Performance Analysis {year}",
                name.replace('_', ' ').title(),
                code,
                year,
                source_url,
                stored_path,
                sha256_hash,
                file_size,
                time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                status,
                notes
            ))
            total_registered += 1

    conn.commit()
    conn.close()

    print(f"[STEP 7 COMPLETE] {total_registered} Pupil Performance slots registered across {len(PUPIL_CYCLES)} evaluation cycles.")
    print(f" -> Verified on disk: {verified_count}/{total_registered}")
    print(f" -> Drop downloaded reports into `./04_pupil_performance_analysis/[CODE]_[SUBJECT]/` and re-run.")

if __name__ == "__main__":
    run_step7()