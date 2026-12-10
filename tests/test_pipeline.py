"""Unit/smoke tests for the ISC library pipeline.

Run:  python -m unittest discover -s tests -v
Pins the bugs fixed in troubleshoot.md (1.1 CWD-relative BASE_DIR,
1.2 legacy relative DB file_paths, 7.1 viewer root-absolute fetches).
Everything is standard-library only; the committed SQLite DB is opened
read-only where used.
"""

import glob
import hashlib
import http.client
import os
import sqlite3
import sys
import threading
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB_DIR = os.path.join(REPO_ROOT, "isc_class12_science_library")
DB_PATH = os.path.join(LIB_DIR, "00_manifests", "library_database.sqlite")
sys.path.insert(0, REPO_ROOT)


def _hash(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


class TestCwdIndependentPaths(unittest.TestCase):
    def test_base_dirs_are_absolute_and_shared(self):
        import analyze_phase5_syllabus as analyze
        import audit_phase3_integrity as audit
        import export_phase6_library as export
        import extract_phase4_questions as extract
        import initialize_repository as init

        for mod in (init, audit, extract, analyze, export):
            self.assertTrue(os.path.isabs(mod.BASE_DIR), mod.__name__)
            self.assertEqual(os.path.normpath(mod.BASE_DIR), os.path.normpath(LIB_DIR))

    def test_pipeline_steps_exist(self):
        import run_pipeline

        for _label, script in run_pipeline.PIPELINE_STEPS:
            self.assertTrue(os.path.exists(os.path.join(REPO_ROOT, script)), script)


class TestResolveDocPath(unittest.TestCase):
    def test_legacy_relative_db_path_resolves(self):
        if not os.path.exists(DB_PATH):
            self.skipTest("committed library_database.sqlite not present")
        import audit_phase3_integrity as audit

        con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
        row = con.execute("SELECT file_path FROM documents LIMIT 1").fetchone()
        con.close()
        self.assertIsNotNone(row)
        resolved = audit.resolve_doc_path(row[0])
        self.assertTrue(os.path.exists(resolved), resolved)


class TestPdfHeader(unittest.TestCase):
    def test_benchmark_text_pdf_passes_html_placeholder_fails(self):
        import audit_phase3_integrity as audit

        good = sorted(glob.glob(os.path.join(LIB_DIR, "03_previous_year_papers", "*/*/*.pdf")))
        # Remaining HTML placeholders (2026 specimen 801 slot still holds a
        # saved error page; syllabuses were replaced with real PDFs 2026-12-10)
        bad = sorted(glob.glob(os.path.join(
            LIB_DIR, "02_specimen_papers", "801_english_language", "ISC_Specimen_Paper_English_Language_801.pdf")))
        self.assertTrue(good and bad)
        self.assertTrue(audit.check_pdf_header(good[0]))
        self.assertFalse(audit.check_pdf_header(bad[0]))


class TestOfficialPdfSlots(unittest.TestCase):
    def test_official_slots_hold_real_pdfs_not_benchmarks(self):
        # Slots replaced with verified CISCE downloads (troubleshoot.md
        # 5.1) must stay real: %PDF- header and far larger than the ~2 KB
        # benchmark fixtures / HTML error templates they replaced.
        if not os.path.exists(DB_PATH):
            self.skipTest("committed library_database.sqlite not present")
        import audit_phase3_integrity as audit

        doc_ids = (
            [f"DOC-SYL-27-{c}" for c in ("801", "860", "861", "862", "863", "868")]
            + [f"DOC-{c}-SPEC-25" for c in ("801", "860", "861", "862", "863", "868")]
            + ["DOC-SPEC-26-861", "DOC-862-SPEC-27"]
            + [f"DOC-APP-2018-{c}" for c in ("801", "860", "861", "862", "863", "868")]
        )
        con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
        for doc_id in doc_ids:
            row = con.execute(
                "SELECT file_path, year FROM documents WHERE document_id = ?", (doc_id,)
            ).fetchone()
            self.assertIsNotNone(row, f"missing document row {doc_id}")
            path = audit.resolve_doc_path(row[0])
            self.assertTrue(os.path.exists(path), f"{doc_id}: {path} missing")
            self.assertGreater(os.path.getsize(path), 100_000, f"{doc_id}: still a placeholder/benchmark")
            self.assertTrue(audit.check_pdf_header(path), f"{doc_id}: not a real PDF")
        con.close()


class TestParseQuestions(unittest.TestCase):
    def test_section_and_marks_parsing(self):
        import extract_phase4_questions as extract

        text = (
            "SECTION A (14 Marks)\n"
            "Question 1\n"
            "State the principle of superposition. [2]\n"
            "Question 2\n"
            "Derive the expression for drift velocity.\n"
        )
        questions = extract.parse_questions_from_text(text, "DOC-861-X", "861", 2026)
        self.assertEqual(len(questions), 2)
        self.assertEqual(questions[0]["section"], "Section A")
        self.assertEqual(questions[0]["marks"], 2)
        self.assertEqual(questions[0]["question_number"], "1")

    def test_instructions_and_answer_key_are_not_questions(self):
        # Real specimen papers (SQP+AK): numbered instructions precede
        # SECTION A; the combined file appends an ANSWER KEY half.
        # Neither may be parsed as questions (troubleshoot.md 5.4).
        import extract_phase4_questions as extract

        text = (
            "Instructions to Candidates\n"
            "1. You are allowed an additional fifteen minutes for reading.\n"
            "2. You must NOT start writing during reading time.\n"
            "SECTION A\n"
            "Question 1\n"
            "Define electric flux. [1]\n"
            "Question 2\n"
            "State Gauss's law. [2]\n"
            "ISC (CLASS XII) SPECIMEN ANSWER KEY 2026\n"
            "ANSWER KEY\n"
            "SECTION A\n"
            "Question 1\n"
            "Solution text that must not be parsed.\n"
        )
        questions = extract.parse_questions_from_text(text, "DOC-SPEC-26-861", "861", 2026)
        self.assertEqual([q["question_number"] for q in questions], ["1", "2"])
        self.assertNotIn("allowed", questions[0]["question_text"])
        self.assertNotIn("Solution", " ".join(q["question_text"] for q in questions))

    def test_question_bearing_type_scope(self):
        # Syllabuses / pupil analyses are reference text, never parsed for
        # questions (their numbered lists are aims/units, not questions).
        import extract_phase4_questions as extract

        self.assertNotIn("official_syllabus", extract.QUESTION_BEARING_TYPES)
        self.assertNotIn("pupil_performance", extract.QUESTION_BEARING_TYPES)
        self.assertIn("specimen_paper", extract.QUESTION_BEARING_TYPES)
        self.assertIn("previous_year_paper", extract.QUESTION_BEARING_TYPES)


class TestClassifySkill(unittest.TestCase):
    def test_heuristics(self):
        import analyze_phase5_syllabus as analyze

        skill, difficulty = analyze.classify_cognitive_skill("Derive an expression for drift velocity.", 3)
        self.assertEqual(skill, "Understanding / Derivation")
        skill, difficulty = analyze.classify_cognitive_skill("State Huygens' principle.", 2)
        self.assertEqual(skill, "Recall / Knowledge")
        self.assertEqual(difficulty, "easy")


class TestViewerStatic(unittest.TestCase):
    def test_no_root_absolute_fetches_and_copies_in_sync(self):
        with open(os.path.join(REPO_ROOT, "viewer.html"), encoding="utf-8") as f:
            viewer = f.read()
        self.assertNotIn("fetch('/00_manifests", viewer)
        self.assertIn("fetchFirstJson", viewer)
        self.assertIn("documents_database_export.json", viewer)
        self.assertIn("escapeHtml", viewer)

        paths = [
            os.path.join(REPO_ROOT, "viewer.html"),
            os.path.join(REPO_ROOT, "index.html"),
            os.path.join(LIB_DIR, "viewer.html"),
        ]
        hashes = {_hash(p) for p in paths}
        self.assertEqual(len(hashes), 1, "viewer.html / index.html / nested viewer.html diverged")


class TestServeViewerApi(unittest.TestCase):
    def test_documents_endpoint(self):
        if not os.path.exists(DB_PATH):
            self.skipTest("committed library_database.sqlite not present")
        import serve_viewer

        server = serve_viewer.socketserver.ThreadingTCPServer(
            ("127.0.0.1", 0), serve_viewer.LibraryHTTPRequestHandler
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            conn = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=10)
            conn.request("GET", "/api/documents")
            resp = conn.getresponse()
            body = resp.read()
            self.assertEqual(resp.status, 200)
            conn.close()
            import json

            docs = json.loads(body)
            self.assertGreater(len(docs), 0)
            self.assertIn("verification_status", docs[0])
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
