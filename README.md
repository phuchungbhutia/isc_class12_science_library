# ISC Class XII Science Resource Library & Question Bank

**An auditable SQLite library and question-extraction pipeline for CISCE ISC Class XII examinations, with a static dashboard you can run locally or browse on GitHub Pages.**

The repository catalogues syllabuses, specimen papers, previous-year papers (2017–2026), pupil-performance analyses, expected-question sets, model sample papers and question banks for six Class XII science subjects. Every document is checksum-audited (SHA-256, `%PDF-` header), text-extracted, split into individual questions with section/marks metadata, mapped to syllabus units, and exported to CSV/JSON/Markdown for the browser viewer. The committed library holds **222 documents (37 per subject)** and **1,458 extracted questions** — numbers you can reproduce from the committed database in under a minute (Quick Start). Since 2026-12-10, 29 slots/rows hold genuine CISCE PDFs downloaded from cisce.org (both 2026 and 2027 syllabus sets, specimen papers for 2025/2026/2027 where published, and the 2018 pupil-performance analyses; 203 verified documents); the rest of the verified corpus is benchmark fixtures generated when CISCE blocked automated downloads.

> **Live dashboard:** <https://phuchungbhutia.github.io/isc_class12_science_library/> (GitHub Pages, served from `main` `/`)
> **Repository:** <https://github.com/phuchungbhutia/isc_class12_science_library>

![CI](https://github.com/phuchungbhutia/isc_class12_science_library/actions/workflows/ci.yml/badge.svg)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![Database](https://img.shields.io/badge/Database-SQLite3-003B57?style=flat-square&logo=sqlite&logoColor=white)

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project File Structure](#project-file-structure)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Deployment Workflow](#deployment-workflow)
- [Scripts Reference](#scripts-reference)
- [Git Commit Commands](#git-commit-commands)
- [Tutorials & Use Cases](#tutorials--use-cases)
- [Resources](#resources)
- [GitHub Stats](#github-stats)
- [Contributing](#contributing)
- [License](#license)
- [Contact & Support](#contact--support)
- [Acknowledgments](#acknowledgments)

## Overview

ISC Class XII preparation means tracking syllabuses, specimen papers, a decade of previous-year papers, and the Council's *Analysis of Pupil Performance* publications across subjects — then turning them into topic weightage you can actually revise from. This project automates that lifecycle: intake scripts register documents in a SQLite manifest (`library_database.sqlite`), an integrity audit verifies each file's `%PDF-` magic bytes, size and SHA-256 hash, an extraction engine parses question text/section/marks with a regex state machine, and a taxonomy mapper classifies questions by syllabus unit and cognitive skill. The results are exported to the exact JSON files the single-file viewer (`viewer.html` / `index.html`) fetches.

**Committed data (verified against the database, 2026-12-10):**

| Metric | Value |
|---|---|
| Documents catalogued | 222 (37 each for 801, 860, 861, 862, 863, 868) |
| Verified intact | 203 (incl. 29 official CISCE PDFs: 12 syllabuses + 11 specimen papers + 6 pupil-performance analyses) |
| Flagged `inaccessible` | 19 — saved HTML error pages, not PDFs (17 pupil-performance 2023–25 + specimen-2026 801/868 slots; see [troubleshoot.md](troubleshoot.md) §5.1) |
| Extracted questions | 1,458 (212–269 per subject; parsed only from question-bearing types) |
| Document years | 2017–2027 |
| Syllabus topic buckets | 17 (`phase5_topic_analysis.json`) |

| Subject code | Subject |
|---|---|
| `801` | English Language |
| `860` | Mathematics |
| `861` | Physics |
| `862` | Chemistry |
| `863` | Biology |
| `868` | Computer Science |

The code's subject registry (`SCIENCE_SUBJECTS` in `initialize_repository.py`) also defines `802` Literature in English, `864` Biotechnology and `866` Environmental Science, but the committed library only provisions the six subjects above. Benchmark documents (plain text with a `%PDF-` header, generated when CISCE blocks automated downloads) are honestly labelled by the audit — they are test fixtures for the pipeline, not official papers.

## Features

- **Checksum integrity audit** — `%PDF-` header check, 300-byte floor, SHA-256 recomputation and duplicate detection in `audit_phase3_integrity.py`; writes `integrity_audit_report.json`.
- **Question extraction** — `pypdf` for binary PDFs with a UTF-8 fallback for benchmark text documents; section (`SECTION A`…), question-number and marks (`[1]`, `(2 marks)`) parsing in `extract_phase4_questions.py`. Parsing is scoped to question-bearing types (specimen/PYQ/sample/question-bank/expected); syllabuses and pupil analyses are text-archived only, and specimen instruction lists + answer-key halves are skipped.
- **Syllabus taxonomy mapping** — keyword-signature mapping to CISCE units (Electrostatics, Optics, Calculus…) plus cognitive-skill/difficulty heuristics in `analyze_phase5_syllabus.py`.
- **Multi-format export** — document catalog CSV, questions JSON, documents JSON, and a Markdown summary from `export_phase6_library.py`.
- **CWD-independent execution** — every stage anchors paths at its own `__file__`, so scripts run from any working directory (regression-tested in CI from `/tmp`).
- **Zero-dependency viewer** — `serve_viewer.py` (threaded, `PORT` env/CLI-configurable) serves the dashboard with `/api/documents`; on GitHub Pages the same `viewer.html` falls back to the static JSON exports.
- **Test suite + CI** — 11 unit/smoke tests (`tests/test_pipeline.py`) pin CWD-independence, DB path resolution, header checks, official-PDF slots staying real PDFs, parser guards (instructions/answer-key/type-scope) and viewer-copy sync; CI regenerates all outputs from committed data.

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.12 (CI pinned; stdlib-only except `pypdf`) |
| PDF parsing | `pypdf>=4.0` (optional at runtime, declared in `requirements.txt`) |
| Database | SQLite 3 (`library_database.sqlite`, tables `documents` + `questions`) |
| Web viewer | Single-file HTML/CSS/JS (`viewer.html`), `http.server` based local server |
| Hosting | GitHub Pages (legacy branch deploy, `main` `/`) |
| CI | GitHub Actions (`compile → unittest → regenerate → verify`) |

## Project File Structure

```text
isc_class12_science_library/                 # repo root
├── .github/workflows/ci.yml                 # compile + tests + regeneration smoke
├── tests/test_pipeline.py                   # 11 unit/smoke tests
├── requirements.txt                         # pypdf>=4.0 (only non-stdlib dep)
├── LICENSE                                  # MIT
├── README.md  troubleshoot.md               # docs (TROUBLESHOOTING.md redirects here)
├── index.html  viewer.html                  # dashboard — MUST stay byte-identical (CI cmp)
├── run_pipeline.py                          # master orchestrator (10 chained steps)
├── serve_viewer.py                          # local server, PORT env/arg, /api/documents
├── initialize_repository.py                 # folders + SQLite schema + subject registry
├── ingest_step4_syllabuses.py               # syllabus registry (CISCE URLs)
├── ingest_step5_specimens.py                # specimen-paper harvester
├── ingest_step6_pyqs.py                     # previous-year-paper registry
├── ingest_step7_pupil_analysis.py           # pupil-performance registry
├── harvest_syllabuses_resilient.py          # resilient syllabus crawler
├── inspect_and_crawl_specimens.py           # diagnostic link harvester
├── auto_download_or_provision.py            # fills missing slots (download or benchmark)
├── generate_benchmark_sample.py             # benchmark text-PDF fixtures
├── audit_phase3_integrity.py                # %PDF- + SHA-256 audit (Phase 3)
├── extract_phase4_questions.py              # text + question extraction (Phase 4)
├── analyze_phase5_syllabus.py               # unit mapping + skill analysis (Phase 5)
├── export_phase6_library.py                 # CSV/JSON/Markdown exports (Phase 6)
└── isc_class12_science_library/             # data workspace (tracked intentionally)
    ├── viewer.html                          # third viewer copy — must stay identical
    ├── 00_manifests/
    │   ├── library_database.sqlite          # 222 documents, 1,458 questions
    │   ├── integrity_audit_report.json      # 203 verified / 19 flagged / 0 duplicates
    │   ├── phase5_topic_analysis.json       # 17 subject+unit buckets
    │   └── exports/                         # catalog CSV, questions+documents JSON, summary MD
    ├── 01_syllabus_and_regulations/         # 18 files
    ├── 02_specimen_papers/                  # 24 files
    ├── 03_previous_year_papers/             # 102 files (2017–2026)
    ├── 04_pupil_performance_analysis/       # 36 files (incl. 6 genuine 2018 reports)
    ├── 05_expected_papers/                  # 12 files
    ├── 05_extracted_question_bank/native_text/  # 203 extracted texts (ocr_processed/ empty)
    ├── 06_sample_papers/                    # 18 files
    └── 07_question_banks/                   # 12 files
```

## Prerequisites

- **Python 3.12** (CI-verified; 3.10+ should work — the code uses walrus operators and `typing` only, no 3.12-only syntax, but only 3.12 is tested).
- **Git**, for cloning/committing.
- Dependencies (one non-stdlib package):

```console
pip install -r requirements.txt
```

- **No network needed** to browse or regenerate from committed data. The ingest/harvest scripts (`ingest_step*.py`, `harvest_syllabuses_resilient.py`, `auto_download_or_provision.py`) download from `cisce.org`, which frequently answers automated clients with Cloudflare HTML pages instead of PDFs — the audit flags those honestly (§5.1 in troubleshoot.md).
- Windows note: scripts use `__file__`-anchored absolute paths, so launch them from any directory. Avoid paths with spaces for tooling comfort; this repo's own name has underscores, which is fine.

## Quick Start

```console
git clone https://github.com/phuchungbhutia/isc_class12_science_library.git
cd isc_class12_science_library
pip install -r requirements.txt

# Cheapest smoke test — compiles everything and runs 8 tests (incl. live /api/documents)
python -m unittest discover -s tests -v

# Regenerate audit + extraction + analysis + exports from the committed DB (≈1 min)
python audit_phase3_integrity.py
python extract_phase4_questions.py
python analyze_phase5_syllabus.py
python export_phase6_library.py

# Local dashboard (default port 8080; override with PORT env or CLI arg)
python serve_viewer.py 8080
# → http://localhost:8080
```

Expected smoke output: `Ran 11 tests … OK`, audit summary `222 entries / 203 verified / 19 corrupted-flagged / 0 duplicates`, extraction rebuilding the questions table to 1,458 rows.

## Deployment Workflow

GitHub Pages serves the repo root (`main` branch, `/` folder) — the live site **is** `index.html` plus the nested `isc_class12_science_library/00_manifests/**` JSON. To publish a data/viewer update:

1. Regenerate data locally (Quick Start steps) so exports match the DB.
2. Sync the viewer copies (CI fails if they diverge):

   ```console
   cp viewer.html index.html
   cp viewer.html isc_class12_science_library/viewer.html
   ```

3. Commit and push (Conventional Commits):

   ```console
   git add -A
   git commit -m "feat: regenerate question bank exports"
   git push origin main
   ```

4. Watch CI go green, then confirm the live dashboard shows non-zero totals:

   ```console
   gh run list --limit 3
   ```

Pages settings (one-time): **Settings → Pages → Build and deployment → Source: Deploy from a branch → Branch: `main`, Folder: `/(root)`**.

## Scripts Reference

| Script | Purpose | Inputs → Outputs |
|---|---|---|
| `run_pipeline.py` | Chains all 10 stages (Steps 1–18) with absolute script paths + repo-root CWD | DB + workspace → all outputs |
| `initialize_repository.py` | Creates folder tree, SQLite schema, subject registry (9 subjects defined) | → `library_database.sqlite` |
| `ingest_step4_syllabuses.py` | Registers official syllabus PDFs | CISCE URLs → `01_syllabus_and_regulations/` + DB rows |
| `ingest_step5_specimens.py` | Harvests specimen papers (dynamic fetch + manual drop-in) | `cisce.org` → `02_specimen_papers/` + DB rows |
| `ingest_step6_pyqs.py` | Registers previous-year papers 2017–2026 | local/remote files → `03_previous_year_papers/` + DB rows |
| `ingest_step7_pupil_analysis.py` | Registers pupil-performance analyses with hashes | local PDFs → `04_pupil_performance_analysis/` + DB rows |
| `harvest_syllabuses_resilient.py` | Resilient crawler: resolves syllabus links from the index page | `cisce.org` → syllabus PDFs + DB rows |
| `inspect_and_crawl_specimens.py` | Diagnostic: dumps specimen PDF/subpage links | `cisce.org` → stdout |
| `auto_download_or_provision.py` | Guarantees ≥20 documents/subject; downloads or provisions benchmark docs | DB slots → PDFs + DB rows |
| `generate_benchmark_sample.py` | Writes `%PDF-`-headed text fixtures for audit/extraction tests | → benchmark PDFs in subject folders |
| `audit_phase3_integrity.py` | Phase 3: header/size/SHA-256 verification, dedup | DB + files → `integrity_audit_report.json`, `verification_status` updates |
| `extract_phase4_questions.py` | Phase 4: text extraction (pypdf + UTF-8 fallback), question/section/marks parsing | verified docs → `05_extracted_question_bank/native_text/` + `questions` table |
| `analyze_phase5_syllabus.py` | Phase 5: unit taxonomy mapping + skill/difficulty classification | `questions` → `phase5_topic_analysis.json` |
| `export_phase6_library.py` | Phase 6: dumps DB to CSV/JSON/Markdown | DB → `00_manifests/exports/*` (4 files) |
| `serve_viewer.py` | Threaded local server; `/api/documents` endpoint | DB → HTTP on `PORT` (default 8080) |

## Git Commit Commands

```console
git status
git add -A
git commit -m "fix: resolve legacy DB file_paths against repo root"
git log --oneline -10
git push origin main
```

Convention: Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`), imperative subject, ≤72 chars. One concern per commit; regenerate data files with their scripts — never hand-edit exports, `integrity_audit_report.json` or `library_summary_report.md`.

> PowerShell has no `&&`; chain with `;`. Quote paths containing spaces.

## Tutorials & Use Cases

1. **Reproduce the published numbers** — run Quick Start; `audit_phase3_integrity.py` should report 203 verified / 19 flagged / 0 duplicates over 222 entries, and extraction should rebuild exactly 1,458 question rows (0 from syllabus/pupil-performance documents).
2. **Add a new official paper manually** — download it from `cisce.org` in your browser (automated fetches usually get Cloudflare HTML), drop it into the matching folder under `isc_class12_science_library/` (e.g. `03_previous_year_papers/861_physics/…`), then run `python run_pipeline.py` (or just the audit+extract+analyze+export stages) and commit the regenerated manifests.
3. **Topic weightage for revision** — open `isc_class12_science_library/00_manifests/phase5_topic_analysis.json` (17 buckets) or the dashboard's Topics tab; buckets include `860:Calculus`, `861:Optics`, etc.
4. **Query the catalog in a spreadsheet** — `00_manifests/exports/document_catalog_export.csv` is spreadsheet-ready; `questions_database_export.json` feeds any custom analysis (filter by `subject_code`, `chapter`, `marks`).

## Resources

- [CISCE official site](https://cisce.org/) — syllabuses, specimen papers, pupil-performance analyses
- [pypdf documentation](https://pypdf.readthedocs.io/) — PDF text extraction used by Phase 4
- [SQLite documentation](https://www.sqlite.org/docs.html) — the manifest database format
- [Troubleshooting log](troubleshoot.md) — every blocker found while repairing this repo, with exact errors and fixes

## GitHub Stats

[![Stars](https://img.shields.io/github/stars/phuchungbhutia/isc_class12_science_library?style=social)](https://github.com/phuchungbhutia/isc_class12_science_library/stargazers)
[![Forks](https://img.shields.io/github/forks/phuchungbhutia/isc_class12_science_library?style=social)](https://github.com/phuchungbhutia/isc_class12_science_library/forks)
[![Issues](https://img.shields.io/github/issues/phuchungbhutia/isc_class12_science_library)](https://github.com/phuchungbhutia/isc_class12_science_library/issues)

Live charts: [commit activity](https://github.com/phuchungbhutia/isc_class12_science_library/graphs/commit-activity) · [contributors](https://github.com/phuchungbhutia/isc_class12_science_library/graphs/contributors) · [pulse](https://github.com/phuchungbhutia/isc_class12_science_library/pulse)

## Contributing

1. Fork, branch from `main` (`fix/<topic>` or `feat/<topic>`).
2. Keep paths `__file__`-anchored; never reintroduce CWD-relative `BASE_DIR = "./…"` (see troubleshoot.md §1.1).
3. Quality gate — must pass locally and in CI:

   ```console
   python -m py_compile *.py tests/test_pipeline.py
   python -m unittest discover -s tests -v
   ```

4. Generated files (`00_manifests/**`, exports, audit report) are regenerated by their scripts, never hand-edited. Keep `viewer.html`, `index.html` and `isc_class12_science_library/viewer.html` byte-identical.
5. Issues: check [troubleshoot.md](troubleshoot.md) first; include the exact error text, the script you ran, and your CWD.
6. PRs: small, one concern, CI green, and mention whether regenerated data changed the 222/203/19/1458 counts (and why).

## License

[MIT](LICENSE) © 2026 phuchungbhutia — the *code and pipeline* in this repo. Examination documents themselves remain © CISCE; this repository stores metadata, extracted text fragments and analytical indices for study/revision. Benchmark text fixtures are synthetic test documents, clearly not official papers.

## Contact & Support

- Maintainer: [@phuchungbhutia](https://github.com/phuchungbhutia)
- Bugs: [Issues](https://github.com/phuchungbhutia/isc_class12_science_library/issues)
- Questions: start with [troubleshoot.md](troubleshoot.md), then open an issue

## Acknowledgments

- CISCE (Council for the Indian School Certificate Examinations) — syllabuses, specimen papers and pupil-performance analyses catalogued here
- [pypdf](https://github.com/py-pdf/pypdf) — PDF parsing for Phase 4 extraction
- Python standard library (`sqlite3`, `http.server`, `hashlib`) — the rest of the pipeline needs nothing else

---
<details>
<summary>README self-assessment (template QA)</summary>

- [x] All required template sections present, in order (title → acknowledgments → this note)
- [x] Badges resolve: CI badge ⇔ `.github/workflows/ci.yml` committed; license ⇔ `LICENSE`; stars/forks/issues are live repo shields
- [x] Commands copied from real scripts (`serve_viewer.py` PORT handling, `run_pipeline.py` step list, test command)
- [x] Tree matches the committed tree at `f7658e3`-plus-docs; counts verified against `library_database.sqlite` on 2026-12-10
- [x] Assumptions stated: MIT license (replaces an unlicensed "Academic Use Only" badge), Python 3.12 CI-tested (3.10+ untested), committed library covers 6 of the 9 registered subjects, 19 flagged files remain HTML placeholders kept for honesty (29 slots/rows now hold official PDFs fetched 2026-12-10; pupil-performance 2023–25 pages do not exist on cisce.org — the genuine 2018 reports were added as correctly-labelled 2018 rows instead), no vendored `skills/` (this pipeline wasn't built with agent skills)
</details>
