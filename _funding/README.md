# Publication Funding Acknowledgements Cache

This directory stores the cached funding acknowledgement index extracted from local publication PDFs (and official-link publications), excluded from Jekyll site builds via `_config.yml`.

> **Scope policy:** Only publications with a **local PDF** (`files/` / `files-other/`) or an **official publisher link** (ACM, IEEE, Springer, etc.) are tracked and queried. ArXiv-only preprints and entries without a local PDF or official publisher link are skipped (`skipped_unofficial`) and are not fetched from arXiv; every query prints how many arXiv-only and other unchecked papers were skipped so you know what may still need manual checking.

> **Note on visibility:** This repository (`zhiyaoxie.github.io`) is public. Keep only publicly available paper acknowledgement metadata here—do **not** store private grant budgets, internal account numbers, or confidential reporting notes.

## Files

- `acknowledgements.json` — Incremental per-publication cache keyed to `_includes/publications-records.md` and file SHA-256 hashes of local PDFs.
- `grants.json` — Canonical grant IDs and alias mappings (e.g., unifying `JLFS-YSF/E-605/26` and `JLFSYSF/E-605/26`).

## Everyday Commands

Run from the repository root:

```bash
# Check if cache is up to date with publications-records.md and local PDFs
python3 _tools/funding.py status

# Incrementally scan newly added or modified local PDFs (unchanged PDFs are skipped)
python3 _tools/funding.py scan

# Also fetch and extract arXiv-only papers (temporary download; PDFs are NOT saved to Git)
python3 _tools/funding.py scan --fetch-arxiv

# Query which papers acknowledge a grant (auto-checks staleness & flags preprint/missing-PDF gaps)
python3 _tools/funding.py query "C6003-24Y"
python3 _tools/funding.py query "26208723" --peer-reviewed --year 2024-2026 --format md
python3 _tools/funding.py query "62304192" --refresh   # auto-scans stale local PDFs first

# Summarize all detected grants and paper counts
python3 _tools/funding.py list-grants

# List papers missing PDFs, lacking detected acks, or indexed only from preprint/arXiv versions
python3 _tools/funding.py missing

# Manually record or verify an acknowledgement (preserved across future scans)
python3 _tools/funding.py set <paper_id> --ack "..." --grants "C6003-24Y,16216825" --camera-ready
```

## Freshness & Preprint Warnings

Every `query` and `list-grants` command compares `acknowledgements.json` against the live `_includes/publications-records.md` and local `files/*.pdf` hashes before printing results:

- **Stale cache warning**: alerts you if new publications were added, a previously missing paper now has a local PDF, or an existing PDF was replaced (e.g., preprint → camera-ready).
- **Preprint / completeness note**: reminds you how many papers in the queried scope still have no PDF or were only indexed from a preprint/arXiv PDF (which may not yet include complete camera-ready funding numbers).
