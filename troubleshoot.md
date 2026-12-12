# Troubleshooting — ISC Class XII Science Resource Library

Every problem hit while building, repairing and publishing this repository, with the exact symptom, the cause, and the fix that shipped. Read this before debugging — most traps are path/encoding issues that repeat across repos.

Migrated and extended 2026-12-10 from the original `TROUBLESHOOTING.md` (now a redirect stub) during the githubfixer repair pass: commits `cbda6b3` (CWD independence, viewer Pages fix) and `f7658e3` (tests + CI).

---

## 1. Setup & environment

### 1.1 Every stage crashed when launched outside the repo root

- **Problem:** Running `python C:\…\isc_class12_science_library\audit_phase3_integrity.py` from any other folder dies immediately: `sqlite3.OperationalError: unable to open database file` (or `FileNotFoundError` for manifests), while the same command works from the repo root.
- **Cause:** 13 scripts defined `BASE_DIR = "./isc_class12_science_library"` — a CWD-relative path, not a script-relative one. The pipeline only ever worked with CWD = repo root.
- **Fix:** Anchor at the script location (applied to all 13 scripts):

  ```python
  BASE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "isc_class12_science_library")
  ```

  `run_pipeline.py` additionally passes absolute script paths and `cwd=ROOT_DIR` to each subprocess. CI pins this by regenerating from `/tmp` (see §3.1), and `tests/test_pipeline.py::TestCwdIndependentPaths` asserts every module's `BASE_DIR` is absolute and equal.

### 1.2 Committed DB rows store CWD-relative `file_path`s

- **Problem:** Even with §1.1 fixed, audit/extraction can't find documents: DB `file_path` values look like `./isc_class12_science_library\01_syllabus_and_regulations\860_mathematics\ISC_Syllabus_Mathematics_860.pdf`.
- **Cause:** Ingest stages ran from the repo root, so `os.path.join(BASE_DIR, …)` with the old relative `BASE_DIR` was baked into the database.
- **Fix:** `resolve_doc_path()` in `audit_phase3_integrity.py` and `extract_phase4_questions.py`: absolute paths pass through; relative ones are anchored at `REPO_ROOT = dirname(BASE_DIR)` and used if they exist:

  ```python
  def resolve_doc_path(stored_path: str) -> str:
      normalized = stored_path.replace("\\", "/")  # legacy rows: Windows separators
      if os.path.isabs(normalized):
          return normalized
      anchored = os.path.join(REPO_ROOT, normalized)
      return anchored if os.path.exists(anchored) or not os.path.exists(normalized) else normalized
  ```

  The separator normalization matters: the first CI run (48589585234) failed `TestResolveDocPath` on Linux with `…/isc_class12_science_library\01_syllabus_and_regulations\…pdf` not existing, because on Linux `\` is a literal character. New ingests store absolute paths, so the legacy branch only matters for old rows. Pinned by `TestResolveDocPath`.

### 1.3 `.gitignore` was a literal PowerShell heredoc

- **Problem:** `.gitignore` contained the text `@" … "@ | Out-File -FilePath .gitignore -Encoding utf8` as its first/last lines — i.e. the file was *created by pasting a heredoc into a wrong shell*, so git saw two garbage patterns and ignored nothing it should have. (Same disease previously found in sibling repo `isc-dashboard`.)
- **Cause:** PowerShell here-strings pasted into `cmd`/another editor become literal file content.
- **Fix:** Rewrote `.gitignore` cleanly: `__pycache__/`, `*.py[cod]`, venvs, editor/OS noise, `*.tmp`, `*.log`, `*.sqlite-journal`. The library DB/manifests/exports under `isc_class12_science_library/` are tracked intentionally and must **not** be ignored — don't add a bare `output/`-style pattern that swallows data dirs.

### 1.4 Importing `serve_viewer` under `unittest` crashed on argv parsing

- **Problem:** After adding `PORT = int(sys.argv[1]) if len(sys.argv) > 1 else …`, the new test suite died at import: `ValueError: invalid literal for int() with base 10: 'discover'` — because `python -m unittest discover` puts `discover` in `sys.argv[1]`.
- **Cause:** Parsing CLI args at import time makes the module unimportable from any other entrypoint.
- **Fix:** Digit-guarded resolver:

  ```python
  def _resolve_port() -> int:
      if len(sys.argv) > 1 and sys.argv[1].isdigit():
          return int(sys.argv[1])
      return int(os.environ.get("PORT", "8080"))
  PORT = _resolve_port()
  ```

### 1.5 Port 8080 already in use

- **Problem:** `OSError: [WinError 10048] Only one usage of each socket address…`
- **Cause:** A previous `serve_viewer.py` instance is still running.
- **Fix:** Pick another port without editing code: `python serve_viewer.py 8085` or `$env:PORT = "8085"`. To kill strays (PowerShell): `Get-Process python* | Stop-Process -Force` — only if no other Python work matters.

### 1.6 Full-pipeline rerun would poison the DB with absolute Windows paths (and clobber official URLs)

- **Problem:** `run_pipeline.py` had never been re-run end-to-end since the §5.1 official-PDF installs (only audit→extract→analyze→export were regenerated). Inspecting the ingest stages before a full rerun showed four regressions waiting to happen: step4/step5/step6/step7, `auto_download_or_provision.py` and `initialize_repository.step_3_ingest_file` stored **absolute Windows `file_path`s** (`C:\Users\…`) — unresolvable by the Linux CI path anchor (§1.2); step5's local-intake branch and the provisioner overwrote verified official `source_url`s with `local_manual_intake`/`local_repository_archive`; step4 marked any downloaded bytes `verified` with no `%PDF-` check; the provisioner hard-coded `verified` for every blueprint file.
- **Cause:** Ingest stages were written for a single Windows workstation; the committed DB's portable relative paths came from the original 2026-09-26 generation, and no stage re-ran after §§5.1/5.4 changed what "verified" means.
- **Fix (2026-12-10, then full `run_pipeline.py` executed — all 10 stages OK in 38s, counts unchanged 222/203/19/1,458):** every ingest stage now stores repo-relative `/` paths (`./isc_class12_science_library/…`); step5 local intake and the provisioner preserve an existing `http(s)` `source_url`; step4 checks the `%PDF-` header before marking `verified`; provisioner status comes from the header check; step7's 2018 rows use the exact per-subject upload URLs. Post-run probe: 0 absolute paths, 0 unresolvable rows, official URLs intact, step4 re-downloaded SYL-2027 byte-identical, step7 verified exactly 7/24 (6 real 2018 reports + the 2023-860 benchmark). One-off scripts deliberately **not** run: `generate_benchmark_sample.py` (overwrites files with benchmarks), `harvest_syllabuses_resilient.py` (superseded duplicate harvester), `inspect_and_crawl_specimens.py` (diagnostic; still points at the wrong-class/Class-XI URL from §5.1).

---

## 2. Dependencies

### 2.1 `pypdf` was used but never declared

- **Problem:** Fresh clone → extraction silently degrades to the text fallback (binary PDFs yield 0 questions) with only an `[EXTRACTION NOTICE: Install 'pypdf']` line; no manifest told anyone to install it.
- **Cause:** No `requirements.txt` existed; the README's prose `pip install pypdf` was easy to miss.
- **Fix:** Added `requirements.txt`:

  ```text
  # The pipeline is standard-library only except for optional PDF parsing.
  pypdf>=4.0
  ```

  Everything else (`sqlite3`, `hashlib`, `http.server`, `urllib`) is stdlib.

### 2.2 pypdf spams `EOF marker not found` 188 times

- **Problem:** Extraction output filled with `EOF marker not found` once per benchmark document.
- **Cause:** Benchmark fixtures are plain text with a `%PDF-` header; pypdf logs the missing EOF marker at ERROR level before the code falls back to UTF-8 reading (which handles them correctly).
- **Fix:** Silence the expected-failure logger in `extract_phase4_questions.py`:

  ```python
  import logging
  logging.getLogger("pypdf").setLevel(logging.CRITICAL)
  ```

---

## 3. Build & verification

### 3.1 CI must regenerate from a foreign CWD

- **Problem:** "Works on my machine" — all stages pass from the repo root, crash from anywhere else (§1.1).
- **Cause:** Local runs always happened in the one directory that made relative paths work.
- **Fix:** `.github/workflows/ci.yml` deliberately `cd /tmp` before running audit → extract → analyze → export, then asserts outputs exist and the three viewer copies are byte-identical (`cmp`). Ingest/download stages are excluded from CI (they need network access to `cisce.org`); everything reproducible from committed data is covered.

---

## 4. Runtime

### 4.1 `urlopen` without timeout hangs harvesters forever

- **Problem:** Ingest scripts occasionally stall indefinitely against `cisce.org`.
- **Cause:** Seven `urllib.request.urlopen(req)` call sites had no `timeout=`.
- **Fix:** `urlopen(req, timeout=30)` / `urlopen(dl_req, timeout=30)` at all 7 sites.

### 4.2 Live dashboard showed 0 questions on GitHub Pages

- **Problem:** Locally the viewer worked; on <https://phuchungbhutia.github.io/isc_class12_science_library/> every card showed 0.
- **Cause:** The viewer fetched root-absolute paths — `fetch('/00_manifests/exports/questions_database_export.json')` and `fetch('/api/documents')`. Under a Pages *project* site those resolve to the domain root (`phuchungbhutia.github.io/00_manifests/…` → 404), and `/api/documents` doesn't exist on static hosting at all. Failures were swallowed (`catch → []`), hiding the bug.
- **Fix:** Relative candidate fetching with `res.ok` checks, tried in order (local server root = nested lib dir; Pages root = repo root):

  ```js
  questionsData = (await fetchFirstJson([
    '00_manifests/exports/questions_database_export.json',
    'isc_class12_science_library/00_manifests/exports/questions_database_export.json',
  ])) || [];
  // documents: '/api/documents' → '…/documents_database_export.json' fallbacks
  ```

  `export_phase6_library.py` now also exports `documents_database_export.json` (222 rows) as the static fallback. Pinned by `TestViewerStatic` (no `fetch('/00_manifests…` may return).

### 4.3 Three viewer copies drift apart

- **Problem:** The same viewer lives at `viewer.html`, `index.html` (Pages entry) and `isc_class12_science_library/viewer.html` (local-server root). Editing one silently breaks the others.
- **Cause:** By design (two web roots), but nothing enforced sync.
- **Fix:** After any viewer edit: `cp viewer.html index.html && cp viewer.html isc_class12_science_library/viewer.html`. CI enforces it with `cmp`; `TestViewerStatic` checks SHA-256 equality.

### 4.4 Dashboard HTML injection via question text

- **Problem:** Extracted question text was interpolated into `innerHTML` unescaped.
- **Cause:** Template literals used `${q.question_text}` directly.
- **Fix:** Added `escapeHtml()` and applied it to question id/chapter/type/text and all document-table fields in the viewer.

### 4.5 HTTP 404 on localhost:8080

- **Problem:** `Error code: 404 - Nothing matches the given URI` at `http://localhost:8080/`.
- **Cause:** `serve_viewer.py` couldn't locate `viewer.html`/manifests (old CWD-relative discovery).
- **Fix:** Fixed by §1.1 anchoring + the server's script-dir-relative `BASE_DIR` discovery (checks `00_manifests/` beside the script, then `isc_class12_science_library/00_manifests/`). If it recurs: confirm all three viewer copies exist (§4.3), then check the port (§1.5).

---

## 5. Data pipeline

### 5.1 CISCE serves HTML, not PDFs, to automated clients — placeholders (28 → 19)

- **Problem:** Audit flagged 28 of 216 documents `inaccessible` / "Corrupted or truncated PDF", including all six `ISC_Syllabus_<Subject>.pdf` files (~302,804 bytes each — suspiciously identical sizes).
- **Cause:** The old direct URLs (`/wp-content/uploads/2024/05/<code>-<Subject>.pdf`) now return CISCE's 404 HTML template, and those bytes had been saved with `.pdf` names. The audit was *correct*: the files start with `<!DOCTYPE html>`, not `%PDF-`. The site was restructured — current files live under `/wp-content/uploads/2025/04/…` etc., linked from year pages such as `/regulations-and-syllabus-isc-2027/` and `/specimen-question-papers-isc-class-xii-2026/`. (Bonus bug found: `/specimen-question-papers-isc/` redirects to the Class **XI** 2019 page, so step 5 was harvesting the wrong class.)
- **Fix (2026-12-10):** With a browser User-Agent the current index pages return 200. Downloaded, verified (`%PDF-` + pypdf text shows the right subject/year), and installed **9 official PDFs** into their slots (DB `source_url` updated; audit recomputed SHA/size/status):
  - 6 syllabuses (`DOC-SYL-*`) from `/regulations-and-syllabus-isc-2026/`: English XI-XII, Mathematics-XII-Revised, Physics XI-XII-Revised, Chemistry-XII-Revised, Biology-XII-Revised, Computer-Science XI-XII.
  - 3 specimen papers (`DOC-SPEC-26-860/862/863`) from `/specimen-question-papers-isc-class-xii-2026/`: `860-MATHEMATICS-SQP-AK.pdf`, `862A-CHEMISTRY-PAPER-1-SQP-AK.pdf`, `863A-BIOLOGY-PAPER-1-SQP-AK.pdf`.
  - `ingest_step4_syllabuses.py` URLs updated to the live 2027-page files + browser UA; `ingest_step5_specimens.py` parent URL fixed to the Class XII 2026 page and its local-intake branch now requires a real `%PDF-` header.
- **Second pass (2026-12-10, later — 20 more official PDFs, 216 → 222 documents):** Re-checked the XII-2026 specimen page (still no 801/868) and swept the remaining benchmark slots that have genuine counterparts, verifying each download (`%PDF-` + pypdf subject/year + parser probe, 0 instruction junk) before installing:\n  - 6× **2027 syllabuses** (`DOC-SYL-27-*`) from the `ingest_step4_syllabuses.py` registry URLs (page 1: `YEAR 2027` + subject code) — replaced ~1.8 KB benchmarks that carried dead 2024/05 `source_url`s.\n  - `DOC-SPEC-26-861` ← `861A-PHYSICS-PAPER-1-SQP-AK.pdf` (the 2026 page's Physics file the first pass missed).\n  - 6× **2025 specimen papers** (`DOC-<code>-SPEC-25`) from `/specimen-question-papers-isc-class-xii-2025/` (`ENGLISH-PAPER-1-LANGUAGE`, `860-MATHEMATICS-SQP-AK`, `861-PHYSICS-SQP-AK`, `862-CHEMISTRY-SQP-AK`, `BIOLOGY-PAPER-1-2`, `868-COMPUTER-SCIENCE-PAPER-1-SQP-AK`).\n  - `DOC-862-SPEC-27` ← `862A-CHEMISTRY-PAPER-1-THEORY-SQP-AK.pdf` — the only one of our six subjects on the XII-2027 page (6 PDFs total: 850/854/855/856/862/891); 2027 specimen slots for the other five subjects stay benchmark until CISCE publishes them.\n  - 6× **2018 pupil-performance analyses** as NEW rows `DOC-APP-2018-<code>` (`ISC_2018_Pupil_Performance_Analysis_<Subject>_<code>.pdf`, source `/wp-content/uploads/2025/03/<Subject>.pdf` from `/analysis-of-pupil-performance-isc-2018/`; page-2 `Year 2018` foreword verified, URL→subject mapping confirmed byte-identical). Correctly labelled 2018 — never slotted under the false 2023–25 years. `ingest_step7_pupil_analysis.py` now registers the 2018 cycle (`ARCHIVE_CYCLES`, per-year `source_url`) and, like step 5, refuses to mark a non-`%PDF-` file `verified` (it previously would have marked the 357 KB HTML placeholders verified on rerun).\n  - `TestOfficialPdfSlots` pins all 20 slots/rows as real PDFs (>100 KB + `%PDF-` header), so a future benchmark re-provision fails tests instead of silently regressing. Official total is now **29 PDFs**; verified 197 → **203**.\n- **Remaining 19 flagged (honest):** specimen 2026 for 801/868 (the XII-2026 page lists only 13 subjects — 801/868 not published there as of 2026-12-10; the XII-2027 page also has neither subject) and 17 pupil-performance slots for 2023–2025 (those year pages do not exist on cisce.org; only 2018 + 2026 pages were found). They stay flagged `inaccessible` until correct-year PDFs are placed. `TestPdfHeader` pins both behaviours: benchmark text-PDF passes, remaining HTML placeholder fails.

### 5.2 Benchmark text-PDFs vs real PDFs

- **Problem:** Most committed "PDFs" are plain text starting with `%PDF-1.4 Benchmark Simulated Document…`. `pypdf` chokes (see §2.2), and newcomers assume the extraction is broken.
- **Cause:** When CISCE blocked downloads, `auto_download_or_provision.py`/`generate_benchmark_sample.py` provisioned syllabus-shaped text fixtures so indent/extract/analyze stages could be developed and tested end-to-end (1,504 questions at the time; current contract in §6.1).
- **Fix:** Working as intended. Phase 4 tries `pypdf` first, then UTF-8 text. Real binary PDFs dropped into the folders take the pypdf path automatically. Fixtures are fixtures — don't present their questions as official CISCE content.

### 5.3 Audit threshold and the misleading reason string

- **Problem:** (Historical) a 4,096-byte `MIN_VALID_PDF_BYTES` flagged compact valid fixtures as corrupt. Current runs still print `File size (302804 bytes) below threshold or missing %PDF- header.` for the §5.1 placeholders — the size is *above* the 300-byte floor; it's the missing header that fails.
- **Cause:** One combined reason string for two checks.
- **Fix:** Threshold is 300 bytes (kept); read the reason as "below threshold **or** missing header" — check the file's first bytes (`%PDF-`?) before debugging further.

### 5.4 Real PDFs pollute the question bank unless parsing is scoped/guarded

- **Problem:** Installing the §5.1 official PDFs and re-running extraction naively would have grown the bank from 1,504 to ~2,000 rows, mostly junk: each real syllabus yielded 41–79 fake "questions" (`1. To enable candidates to acquire knowledge…`, unit tables), and combined specimen papers (SQP+AK) yielded instruction items (`1. You are allowed… reading time`) plus a full duplicate answer-key half.
- **Cause:** The parser treated every anchored-numbered line as a question start and parsed *every* verified document type, including syllabuses and pupil analyses.
- **Fix (in `extract_phase4_questions.py`, pinned by `TestParseQuestions`):**
  1. **Type scope** — only `QUESTION_BEARING_TYPES` (specimen/PYQ/sample/question-bank/expected) are parsed; syllabuses + pupil-performance analyses are still text-extracted to `native_text/` as references. (Side effect: ~200 benchmark syllabus/pupil junk questions left the bank — intended.)
  2. **Instruction guard** — bare numbered-list matches (`3. …`) count as question starts only after a SECTION heading or explicit `Question N` has been seen (`anchored` flag).
  3. **Answer-key stop** — parsing breaks at an `ANSWER KEY` line (combined SQP+AK files).
  4. **Full rebuild** — `DELETE FROM questions` at extraction start, so documents that stop being parsed can't linger via `INSERT OR REPLACE`.
  Result on the first-pass real specimen PDFs: 22/23/18 clean questions (was 58/62/48), 0 questions from syllabus/pupil docs. The §5.1 second-pass specimen PDFs parsed just as cleanly (2025: 4/22/26/25/19/11 per subject, 2026-861: 27, 2027-862: 21; 0 instruction junk in every probe). Current bank = **1,458 rows** (console counts parsed appends, 1,460 — two REPLACE collisions; DB/export row count is the contract).

### 5.5 Rebuild the database from scratch

- **Problem:** DB desync / duplicate questions after manual file moves.
- **Fix:**

  ```console
  rm isc_class12_science_library/00_manifests/library_database.sqlite
  rm -rf isc_class12_science_library/00_manifests/exports/*
  python run_pipeline.py
  ```

  Warning: ingest stages re-download from `cisce.org` (see §5.1), and `auto_download_or_provision.py` re-provisions benchmarks. Back up the committed DB first if you value the 1,458-question mixed corpus (203 verified incl. 29 official PDFs) over a fresh crawl.

---

## 6. QA & finishing

### 6.1 Regenerated counts are the QA contract

- **Problem:** Hand-edited exports/report drift from the DB with no alarm.
- **Fix:** The numbers **222 documents / 203 verified / 19 inaccessible / 0 duplicates / 1,458 questions / 17 topic buckets** are the regression contract (updated 2026-12-10 after the official-PDF passes, §5.1/§5.4). `extract_phase4_questions.py` deletes and rebuilds the `questions` table each run, so re-running must reproduce exactly 1,458 rows with 0 questions from syllabus/pupil-performance documents. CI asserts non-empty outputs + viewer `cmp` equality; `TestServeViewerApi` asserts `/api/documents` returns rows with `verification_status`; `TestOfficialPdfSlots` asserts the §5.1 official slots still hold real PDFs.

### 6.2 No `fps`/`blackdetect`-style tooling needed here

- **Problem:** N/A for this repo (no media pipeline) — listed to prevent cargo-culting fixes from sibling projects.
- **Fix:** QA = `py_compile` + `unittest` + foreign-CWD regeneration (§3.1). Nothing else.

---

## 7. Publishing & repo

### 7.1 GitHub Pages is a legacy branch deploy — `index.html` at root is the site

- **Problem:** Expecting a workflow-driven Pages build; or pushing data without syncing `index.html`.
- **Cause:** Pages source is `main` `/` (legacy), so the *committed* `index.html` + nested manifests are what's served. There is no build step to rescue a stale copy.
- **Fix:** Sync viewer copies (§4.3), commit, push, watch CI, then load the live URL and confirm non-zero totals. Settings: **Settings → Pages → Deploy from a branch → `main` / `(root)`**.

### 7.2 License badge claimed "Academic Use Only" but no LICENSE existed

- **Problem:** README badge said *License: Academic Use Only*; the repo root had no `LICENSE` file at all.
- **Fix:** Added MIT `LICENSE` (© 2026 phuchungbhutia) and corrected the badge. CISCE documents themselves remain © CISCE — the MIT grant covers this repo's code/pipeline (stated in README §License).

### 7.3 `gh` multi-account: wrong active account pushes to the wrong owner

- **Problem:** `gh` shows two logged-in accounts (e.g. `phuchungbhutia` active + `sikkimlfa` inactive); repo operations silently target the active one.
- **Fix:** Always check `gh auth status` before `gh repo create/push` and confirm `Active account: true` is the intended owner. Judge `gh`/`git` success by output text — PowerShell surfaces stderr as `NativeCommandError` exit 1 even on success.

### 7.4 Remote not found / fetch-first / PAT failures (legacy entries)

- **Problem:** `fatal: repository … not found`; `! [rejected] main -> main (fetch first)`; repeated password prompts.
- **Cause:** Wrong username spelling (`phuchungbutia` vs `phuchungbhutia`), repo not created on GitHub yet, diverged history (GitHub seeded a README), or GitHub rejecting account passwords at the terminal.
- **Fix:**

  ```console
  git remote set-url origin https://github.com/phuchungbhutia/isc_class12_science_library.git
  git remote -v
  git pull --rebase origin main   # for fetch-first
  git push origin main
  ```

  For auth: use a classic PAT (`repo` scope) via credential helper — never embed tokens in a committed remote URL. If credential loops persist, clear stale `git:https://github.com` entries in Windows Credential Manager. (Use `--force-with-lease`, never bare `--force`, if you truly must rewrite `main`.)

---

*Last updated 2026-12-10 alongside the CWD-independence + viewer-Pages repair, the official-PDF replacement passes (§5.1/§5.4: 29 official PDFs, 222 documents / 203 verified / 1,458 questions), and the first full `run_pipeline.py` rerun (§1.6). Add an entry whenever a problem costs more than 15 minutes to diagnose.*


---

## 8. githubfixer verification pass (2026-12-12)

### 8.1 Thin lint workflow added alongside the full CI pipeline
- **Problem:** CI existed (`.github/workflows/ci.yml`) but there was no lightweight `lint.yml` gate; syntax regressions only surfaced inside the full pipeline run.
- **Cause:** the original repair pass optimised for one comprehensive workflow.
- **Fix:** added `.github/workflows/lint.yml` (byte-compile plus the existing the existing unit/smoke tests) so a fast, focused check runs on every push and pull request next to the full pipeline, which still regenerates outputs.
- Re-verified in the 2026-12-12 githubfixer pass across all 11 assigned repositories; see the lint workflow runs for the live result.
