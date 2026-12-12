# Website maintenance

- This repository is Zhiyao Xie's Jekyll academic website. Preserve the approved V3.4 Unified Violet design unless explicitly asked to change it.
- Work on a named working branch. Do not push, merge into the publishing branch, deploy, change DNS, rewrite history, or delete resources unless the user explicitly authorizes that action.
- Before editing, run `git status --short --branch`. Preserve unrelated user changes. Do not automatically stash or discard them.
- Do not execute the legacy `fastpush.sh`; it commits and pushes without a review step.
- Publications have one canonical source: `_includes/publications-records.md`. Research selections and descriptions live in `_data/research_directions.json`; shared rendering is in `_includes/research-*.html`.
- Preserve full titles, author order, student underlines, corresponding-author marks, venues, years, awards and existing links. Never invent missing information. If a selected paper's first line changes, update its `match` and run the reference validator.
- `_includes/media-coverage.md` is included at the end of News. Blog articles were intentionally removed.
- Home statistics are maintained in `_includes/home-statistics.html`. EDA subgroup counts are computed from the canonical publication records. Other statistics and citation badges are author-provided; do not silently change them.
- Preserve original photos, seven-photo gallery order, 20-second interval, student portrait placeholders, old URLs, CNAME, and existing PDF/PPT/video resources.
- Use `_tools/site check` after content edits and `_tools/site build` after layout/template/JavaScript edits. Keep checks proportional. Do not add dependencies or frameworks without a concrete need.
- Keep generated ZIPs, screenshots, standalone HTML, caches, and gems outside version control. Do not blanket-ignore `files/` or other published resource directories.
- Multi-computer handoff requires an explicit Git commit and an authorized push of the working branch; uncommitted local edits do not sync. Do not assume a branch push is safe for production until Pages/Actions settings have been inspected.
- Summarize changed files and validation. Distinguish local success from an unverified production build.
