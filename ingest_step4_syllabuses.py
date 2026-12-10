#!/usr/bin/env python3
"""
Step 4: Register and Ingest Official CISCE Syllabuses for Science Stream
"""

import json
import os
import sqlite3
import time
import urllib.request
import urllib.error
from initialize_repository import BASE_DIR, DB_PATH, compute_sha256

# Official CISCE publication registry for Class XII Science Syllabuses.
# URLs updated 2026-12-10: the old /wp-content/uploads/2024/05/<code>-<Subject>.pdf
# pattern returns 404 HTML pages (the 28 "corrupt" placeholders in the DB).
# These are the live files linked from
# https://cisce.org/regulations-and-syllabus-isc-2027/ (verified %PDF-).
SYLLABUS_TARGETS = [
    {
        "doc_id": "DOC-SYL-27-860",
        "subject": "Mathematics",
        "code": "860",
        "year": 2027,
        "url": "https://cisce.org/wp-content/uploads/2025/04/17.-ISC-Mathematics.pdf",
        "rel_path": "01_syllabus_and_regulations/860_mathematics/ISC_2027_Syllabus_Mathematics_860.pdf"
    },
    {
        "doc_id": "DOC-SYL-27-861",
        "subject": "Physics",
        "code": "861",
        "year": 2027,
        "url": "https://cisce.org/wp-content/uploads/2026/02/ISC-2027-Physics.pdf",
        "rel_path": "01_syllabus_and_regulations/861_physics/ISC_2027_Syllabus_Physics_861.pdf"
    },
    {
        "doc_id": "DOC-SYL-27-862",
        "subject": "Chemistry",
        "code": "862",
        "year": 2027,
        "url": "https://cisce.org/wp-content/uploads/2025/04/19.-ISC-Chemistry-1.pdf",
        "rel_path": "01_syllabus_and_regulations/862_chemistry/ISC_2027_Syllabus_Chemistry_862.pdf"
    },
    {
        "doc_id": "DOC-SYL-27-863",
        "subject": "Biology",
        "code": "863",
        "year": 2027,
        "url": "https://cisce.org/wp-content/uploads/2025/04/20.-ISC-Biology.pdf",
        "rel_path": "01_syllabus_and_regulations/863_biology/ISC_2027_Syllabus_Biology_863.pdf"
    },
    {
        "doc_id": "DOC-SYL-27-868",
        "subject": "Computer Science",
        "code": "868",
        "year": 2027,
        "url": "https://cisce.org/wp-content/uploads/2025/04/25.-ISC-Computer-Science.doc.pdf",
        "rel_path": "01_syllabus_and_regulations/868_computer_science/ISC_2027_Syllabus_ComputerScience_868.pdf"
    },
    {
        "doc_id": "DOC-SYL-27-801",
        "subject": "English Language",
        "code": "801",
        "year": 2027,
        "url": "https://cisce.org/wp-content/uploads/2025/04/2.-ISC-English.pdf",
        "rel_path": "01_syllabus_and_regulations/801_english_language/ISC_2027_Syllabus_English_Language_801.pdf"
    }
]

def harvest_step4():
    print("[STEP 4] Initiating Tier 1 CISCE Syllabus Retrieval...")
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # Browser-like UA: CISCE serves its 404/HTML template to non-browser UAs.
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "application/pdf,*/*;q=0.8",
        "Referer": "https://cisce.org/",
    }

    for item in SYLLABUS_TARGETS:
        full_dest = os.path.join(BASE_DIR, item["rel_path"])
        os.makedirs(os.path.dirname(full_dest), exist_ok=True)
        
        status = "unverified"
        sha256_hash = None
        file_size = 0
        notes = ""

        req = urllib.request.Request(item["url"], headers=headers)
        try:
            print(f" -> Fetching {item['subject']} ({item['code']})...")
            time.sleep(2.0)  # Rate limiting compliance
            with urllib.request.urlopen(req, timeout=30) as resp, open(full_dest, "wb") as out_file:
                out_file.write(resp.read())
            
            sha256_hash = compute_sha256(full_dest)
            file_size = os.path.getsize(full_dest)
            # A saved HTML error page must not be recorded as verified
            # (same bug class as step5 local intake / step7 pupil).
            with open(full_dest, "rb") as fh:
                is_pdf = fh.read(5).startswith(b"%PDF-")
            if is_pdf:
                status = "verified"
                notes = "Official Tier 1 syllabus document acquired."
            else:
                status = "inaccessible"
                notes = "Downloaded content is not a PDF (HTML error page); see troubleshoot.md 5.1."
        except urllib.error.HTTPError as he:
            status = "inaccessible"
            notes = f"HTTP Error {he.code}: {he.reason}. Verify live endpoint under cisce.org/regulations-and-syllabuses-isc/"
        except Exception as e:
            status = "inaccessible"
            notes = f"Retrieval error: {str(e)}"

        # Upsert into audit SQLite
        cur.execute("""
            INSERT OR REPLACE INTO documents 
            (document_id, title, board, examination, class, stream, subject, subject_code,
             year, document_type, solved_status, source_tier, source_url, file_path,
             sha256, file_size_bytes, mime_type, download_date, verification_status, notes)
            VALUES (?, ?, 'CISCE', 'ISC', 'XII', 'Science', ?, ?, ?, 'official_syllabus',
                    'unsolved', 'Tier 1', ?, ?, ?, ?, 'application/pdf', ?, ?, ?)
        """, (
            item["doc_id"],
            f"ISC Class XII {item['subject']} Syllabus {item['year']}",
            item["subject"],
            item["code"],
            item["year"],
            item["url"],
            # Repo-relative '/' path (absolute Windows paths break Linux CI).
            "./isc_class12_science_library/" + item["rel_path"],
            sha256_hash,
            file_size,
            time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            status,
            notes
        ))
        conn.commit()
        print(f"    [{status.upper()}] Status recorded for {item['doc_id']}.")

    conn.close()
    print("[STEP 4 COMPLETE] All targets registered and audited.")

if __name__ == "__main__":
    harvest_step4()