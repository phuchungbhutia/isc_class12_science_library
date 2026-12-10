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

  `export_phase6_library.py` now also exports `documents_database_export.json` (216 rows) as the static fallback. Pinned by `TestViewerStatic` (no `fetch('/00_manifests…` may return).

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

### 5.1 CISCE serves HTML, not PDFs, to automated clients — 28 files are placeholders

- **Problem:** Audit flags 28 of 216 documents `inaccessible` / "Corrupted or truncated PDF", including all six `ISC_Syllabus_<Subject>.pdf` files (~302,804 bytes each — suspiciously identical sizes).
- **Cause:** `cisce.org` answers automated downloads with Cloudflare HTML pages. Those bytes were saved with `.pdf` names. The audit is *correct*: the files start with `<!DOCTYPE html>`, not `%PDF-`.
- **Fix:** None applied to the data — deliberately. Deleting or "fixing" them by hand would falsify the audit trail. The 28 slots (6 syllabuses, 5 specimen papers, 17 pupil-performance analyses) stay flagged `inaccessible` until real PDFs are placed by a human browser download (§Tutorials in README). `TestPdfHeader` pins both behaviours: benchmark text-PDF passes, HTML placeholder fails.

### 5.2 Benchmark text-PDFs vs real PDFs

- **Problem:** Most committed "PDFs" are plain text starting with `%PDF-1.4 Benchmark Simulated Document…`. `pypdf` chokes (see §2.2), and newcomers assume the extraction is broken.
- **Cause:** When CISCE blocked downloads, `auto_download_or_provision.py`/`generate_benchmark_sample.py` provisioned syllabus-shaped text fixtures so indent/extract/analyze stages could be developed and tested end-to-end (1,504 questions).
- **Fix:** Working as intended. Phase 4 tries `pypdf` first, then UTF-8 text. Real binary PDFs dropped into the folders take the pypdf path automatically. Fixtures are fixtures — don't present their questions as official CISCE content.

### 5.3 Audit threshold and the misleading reason string

- **Problem:** (Historical) a 4,096-byte `MIN_VALID_PDF_BYTES` flagged compact valid fixtures as corrupt. Current runs still print `File size (302804 bytes) below threshold or missing %PDF- header.` for the §5.1 placeholders — the size is *above* the 300-byte floor; it's the missing header that fails.
- **Cause:** One combined reason string for two checks.
- **Fix:** Threshold is 300 bytes (kept); read the reason as "below threshold **or** missing header" — check the file's first bytes (`%PDF-`?) before debugging further.

### 5.4 Rebuild the database from scratch

- **Problem:** DB desync / duplicate questions after manual file moves.
- **Fix:**

  ```console
  rm isc_class12_science_library/00_manifests/library_database.sqlite
  rm -rf isc_class12_science_library/00_manifests/exports/*
  python run_pipeline.py
  ```

  Warning: ingest stages re-download from `cisce.org` (see §5.1 — expect HTML placeholders), and `auto_download_or_provision.py` re-provisions benchmarks. Back up the committed DB first if you value the 1,504-question state over a fresh crawl.

---

## 6. QA & finishing

### 6.1 Regenerated counts are the QA contract

- **Problem:** Hand-edited exports/report drift from the DB with no alarm.
- **Fix:** The numbers **216 documents / 188 verified / 28 inaccessible / 0 duplicates / 1,504 questions / 14 topic buckets** are the regression contract. `extract_phase4_questions.py` deletes and re-inserts the `questions` table each run, so re-running must reproduce exactly 1,504. CI asserts non-empty outputs + viewer `cmp` equality; `TestServeViewerApi` asserts `/api/documents` returns rows with `verification_status`.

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

*Last updated 2026-12-10 alongside the CWD-independence + viewer-Pages repair (`cbda6b3`, `f7658e3`). Add an entry whenever a problem costs more than 15 minutes to diagnose.*
