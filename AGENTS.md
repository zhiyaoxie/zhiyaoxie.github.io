# Website maintenance guide

This is Zhiyao Xie's academic website: https://zhiyaoxie.com/.
Repository: https://github.com/zhiyaoxie/zhiyaoxie.github.io.
Keep this file as durable guidance for future agents, not a chat transcript or task log. Read `README.md` for everyday commands and the content-file map. The user's current instructions determine the requested scope.

## Start each task

- Inspect `git status --short --branch`, the current remote, and relevant files before editing. Preserve unrelated edits; never automatically stash, discard, or overwrite them.
- Use the current checkout as the source of truth. Do not assume another computer's files, dependencies, credentials, or chat history are available.
- Keep changes focused on the request. Routine edits can stay on the user's current branch; use a separate working branch for larger changes when useful. Do not switch branches with unrelated edits without checking their implications.
- Complete authorized local work without repeatedly asking about established design choices. Ask only for information or authorization that is actually missing.

## Design and content

- Maintain the existing Jekyll + Markdown + CSS + JavaScript architecture and Unified Violet design unless the user requests a redesign. Avoid unnecessary frameworks and dependencies.
- Preserve the personal/research homepage, information density, navigation, responsive layouts, real photos, gallery order and behavior, and student-photo placeholders unless the task changes them.
- Keep existing page URLs, resource paths, attribution, and `LICENSE`. Do not remove academic resources merely because a text search finds no reference: external sites may link to them.
- Preserve exact publication titles, author order, student and corresponding-author marks, venues, dates, acceptance rates, awards, and resource links. Never invent academic claims or links. Citation/star counts are author-provided unless explicitly verified; do not silently update them.

## Shared data and editing rules

- `_includes/publications-records.md` is the canonical publication source. `## Preprints` sits above `## Peer-reviewed publications` and is split out by `_pages/publications.md` and `_includes/home-statistics.html` so preprints remain searchable on `/publications/` without entering peer-reviewed totals or EDA counts.
- Keep publication author lines inside `<span style="color:DimGray; font-size:85%">...</span>`, underline supervised HKUST students per `_pages/students.md`, and bold `Zhiyao Xie` (with `\*` when corresponding author). `assets/css/violet.css` and `assets/js/violet-publications.js` (`.author-nowrap`) keep individual author names from splitting across lines while keeping ASCII spaces intact for search.
- Research selections and descriptions are in `_data/research_directions.json`, rendered by shared `_includes/research-*.html` templates. When changing the first line of a selected publication, update its JSON `match` and run the reference validator. Removing a paper from a research selection must not remove its full publication record.
- The six research directions organize homepage/Research showcases, not the full publication database. Preserve the full page's keyword, year, and venue filters and its peer-reviewed-only count.
- `_includes/home-statistics.html` holds homepage statistics. EDA venue subtotals derive from peer-reviewed publication records; other headline figures require intentional updates.
- Media coverage belongs at the end of News via `_includes/media-coverage.md`. Homepage news summaries and the full News page are maintained separately; consider both when updating news. On `/news/`, separate calendar years with `----`; in homepage `Latest News`, keep the trailing 12-month window from the newest item (`YYYY/MM` through `(YYYY-1)/MM`).
- Prefer existing shared sources over duplicate content. Check the actual files for current names, order, counts, and implementation details rather than keeping snapshots of those values here.

## Funding acknowledgement index

- `_funding/acknowledgements.json`, `_funding/grants.json`, and `_tools/funding.py` maintain an incremental cache of publication funding acknowledgements. `_funding` and `_tools` are excluded from Jekyll builds in `_config.yml` and are never rendered on the website; remember this GitHub repository is public, so store only public paper acknowledgement metadata here (no private budgets or internal account codes).
- **Scope policy**: Only track and query publications that have a **local PDF** (`files/` or `files-other/`) or an **official publisher link** (ACM, IEEE, Springer, etc.). Do **not** fetch arXiv-only preprints or papers that lack both a local PDF and an official publisher link (`status: "skipped_unofficial"`). However, whenever answering a funding query, **always report how many arXiv-only (and other unchecked) papers were skipped** so the user knows which papers might still need manual checking.
- When asked which publications acknowledge a research fund or grant, **always** query via `_tools/funding.py` (or read `_funding/acknowledgements.json`) instead of re-reading PDFs from scratch.
- Before answering a funding query, check freshness (`python3 _tools/funding.py status` or `query --refresh`). If new publications or new/replaced local PDFs are detected, run `python3 _tools/funding.py scan` first. Always note any in-scope papers that still have `missing_pdf` or `is_preprint_version: true`.
- Whenever adding new publication PDFs or replacing a preprint PDF with a camera-ready PDF, run `python3 _tools/funding.py scan` to keep `_funding/acknowledgements.json` up to date.

## Visitor map and automated stats

- `_includes/visitors.html`, `assets/css/visitors.css`, and `assets/js/visitors.js` render the homepage `Global visitors` map when `show_visitor_stats: true` in `_config.yml` (or during `localhost` / `127.0.0.1` preview). `_layouts/violet.html` appends `?v={{ site.time | date: '%s' }}` to CSS/JS assets so rebuilds bust browser caches.
- `_data/visitor_stats.json` acts as the inline baseline and fallback; production waits briefly for live `7 days` / `30 days` / `All time` aggregates from the orphan `visitor-data` branch (`visitor-stats.json`, refreshed every 6 hours by `.github/workflows/update-visitor-stats.yml` and `_tools/export-visitor-stats.py` using `POSTHOG_PERSONAL_API_KEY`) with a 5-minute `localStorage` cache before falling back to inline data, avoiding stale-number flash. `sync-up.sh` also best-effort refreshes `_data/visitor_stats.json` before staging commits when `POSTHOG_PERSONAL_API_KEY` (env or Keychain) is available.
- Preserve `China Mainland` naming, `Hong Kong` / `Singapore` city-region merging, `(city unrecorded)` aggregate markers, and lossless country/city totals in `_tools/export-visitor-stats.py` and `visitors.js`. Pushing changes under `.github/workflows/` requires a GitHub token with `workflow` scope.

## Homepage photos

- Whenever adding or replacing a homepage photo, automatically generate or refresh its matching `images/webp/<basename>.webp` in the same edit. Follow the conversion settings in `README.md`. Preserve the original in `images/` and keep existing public URLs working.
- Reference the WebP copy from the homepage for large gallery photos (using lazy loading and asynchronous decoding); load the above-the-fold portrait eagerly, and `/images/zhiyaoProfile.jpg` may be referenced directly when the original JPEG is already compact and sharper than re-encoded WebP. Keep full-resolution photos on the Photos page. Verify the rendered paths and include the WebP assets with the site changes.

## Validation

- After content edits, run `bash _tools/site check`. After template, CSS, or JavaScript edits, also run `bash _tools/site build` and inspect the affected page when feasible.
- For documentation-only edits, check the diff and referenced commands/paths; no full site build is needed.
- Keep testing proportional. Report what passed and any unverified behavior; a local build or successful Push does not prove production deployment succeeded.
- Use `README.md` for dependency setup and preview commands. Keep generated output, ZIPs, screenshots, caches, and installed gems out of Git; do not blanket-ignore published resource folders.

## Multi-computer sync and publishing

- Each computer uses its own clone outside Dropbox, normally `~/Sites/zhiyaoxie-website`. GitHub synchronizes committed and pushed files, not local chat history or uncommitted changes.
- `bash sync-down.sh` updates a clean `master` checkout using fast-forward only. On other branches, inspect the upstream and use the appropriate Git workflow.
- `bash sync-up.sh ["message"]` stages all non-ignored changes, commits, and pushes `master`. An omitted or blank message defaults to `Update website`. Review the full diff first; do not use it if unrelated edits would be included.
- GitHub Pages is configured to deploy from `master`. Pushing that branch publishes the site. Do not Push, merge into the publishing branch, deploy, change DNS, force-push, or rewrite history without explicit authorization in the current task. A previous task's release approval is not standing permission to publish future edits.
- If local and remote work diverge, preserve both and resolve deliberately; do not force-sync or discard changes. Git author name/email is not proof of the authenticated GitHub account.

## Keeping this guide useful

Update this file when enduring maintenance rules or architecture change, and update `README.md` when everyday commands change. Keep temporary plans, exact publication counts, machine-specific paths, and chat handoffs out of this guide. Summarize completed work and remaining issues concisely in chat.
