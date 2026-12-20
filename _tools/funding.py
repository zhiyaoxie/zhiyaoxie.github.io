#!/usr/bin/env python3
"""Incremental publication funding acknowledgement index and query tool.

Parses `_includes/publications-records.md`, incrementally extracts funding
acknowledgements from local PDFs (and optionally arXiv PDFs on demand), caches
results in `_funding/acknowledgements.json`, detects stale/new/changed PDFs on
every query, and flags preprint/arXiv papers whose camera-ready funding numbers
may be incomplete.

Zero external Python dependencies on macOS (uses built-in PDFKit via osascript;
falls back to pypdf / pdftotext if available on non-macOS systems).
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PUBS_FILE = ROOT / "_includes" / "publications-records.md"
FUNDING_DIR = ROOT / "_funding"
CACHE_FILE = FUNDING_DIR / "acknowledgements.json"
GRANTS_FILE = FUNDING_DIR / "grants.json"

SCHEMA_VERSION = 1

# JXA script using macOS PDFKit to extract page texts in one batch process.
JXA_EXTRACT_SCRIPT = r"""
ObjC.import("Foundation");
ObjC.import("PDFKit");

function run(argv) {
  var results = {};
  for (var i = 0; i < argv.length; i++) {
    var p = argv[i];
    try {
      var url = $.NSURL.fileURLWithPath(p);
      var doc = $.PDFDocument.alloc.initWithURL(url);
      if (!doc || doc.isNil()) {
        results[p] = { error: "Failed to open PDF" };
        continue;
      }
      var count = doc.pageCount;
      var pages = [];
      for (var j = 0; j < count; j++) {
        var page = doc.pageAtIndex(j);
        var s = page ? page.string : null;
        pages.push(s && !s.isNil() ? ObjC.unwrap(s) : "");
      }
      results[p] = { page_count: count, pages: pages };
    } catch (e) {
      results[p] = { error: String(e) };
    }
  }
  return JSON.stringify(results);
}
"""


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def strip_html_and_md(text: str) -> str:
    # Remove kramdown attribute lists {: ...}
    text = re.sub(r"\{:[^}]*\}", "", text)
    # Replace markdown links [label](url) with label
    text = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", text)
    # Remove HTML tags
    text = re.sub(r"<[^>]+>", "", text)
    # Remove markdown emphasis
    text = text.replace("**", "").replace("\\*", "*")
    # Collapse whitespace
    text = re.sub(r"\s+", " ", text).strip()
    return text


def slugify(text: str, max_len: int = 48) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", text.lower()).strip("_")
    return s[:max_len] or "paper"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return f"sha256:{h.hexdigest()}"


def parse_publications(pubs_file: Path = PUBS_FILE) -> list[dict[str, Any]]:
    """Parse `_includes/publications-records.md` into structured publication records."""
    text = pubs_file.read_text(encoding="utf-8")
    lines = text.splitlines()

    section = "unknown"
    year_hdr: int | None = None
    early_access = False
    raw_entries: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None

    for idx, line in enumerate(lines, 1):
        if line.startswith("## "):
            if cur:
                raw_entries.append(cur)
                cur = None
            section = line[3:].strip()
            year_hdr = None
            early_access = False
            continue
        m_yr = re.search(r"In\s+(20\d{2})\s*:", line)
        if m_yr:
            if cur:
                raw_entries.append(cur)
                cur = None
            year_hdr = int(m_yr.group(1))
            early_access = False
            continue
        if cur is None and "Journals under Early Access" in line:
            year_hdr = None
            early_access = True
            continue
        if "Before joining HKUST" in line:
            if cur:
                raw_entries.append(cur)
                cur = None
            year_hdr = None
            early_access = False
            continue

        if line.startswith("* ["):
            if cur:
                raw_entries.append(cur)
            cur = {
                "line": idx,
                "section": section,
                "year_hdr": year_hdr,
                "early_access": early_access,
                "lines": [line],
            }
        elif cur is not None:
            if line.strip() == "" or line.strip().startswith("----"):
                raw_entries.append(cur)
                cur = None
            else:
                cur["lines"].append(line)

    if cur:
        raw_entries.append(cur)

    section_map = {
        "Preprints": "preprint",
        "Peer-reviewed publications": "peer_reviewed",
        "Book Chapter": "book_chapter",
        "Ph.D. Dissertation": "dissertation",
        "Patent": "patent",
    }

    parsed: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for item in raw_entries:
        block = "\n".join(item["lines"])
        first_line = item["lines"][0]

        m_tag = re.match(r"^\*\s*\[([^\]]+)\]", first_line)
        venue_tag = m_tag.group(1).strip() if m_tag else ""

        m_title = re.search(
            r'<span\s+style="color:DarkBlue">(.*?)</span>\s*$',
            first_line.strip(),
        )
        if m_title:
            title = strip_html_and_md(m_title.group(1))
        else:
            # Fallback: strip leading badge link
            rest = re.sub(r"^\*\s*\[[^\]]+\]\([^\)]+\)\{:[^}]*\}\s*", "", first_line)
            title = strip_html_and_md(rest)

        authors = ""
        venue_line = ""
        for ln in item["lines"][1:]:
            if "color:DimGray" in ln and not authors:
                authors = strip_html_and_md(ln)
            elif not venue_line and ("font-size:95%" in ln or "arXiv preprint" in ln):
                # Strip trailing buttons like [pdf](...) [arxiv](...)
                clean_v = re.sub(r"\[[^\]]+\]\([^\)]+\)\{:[^}]*\}", "", ln)
                venue_line = strip_html_and_md(clean_v)

        # Extract local PDF path (files/... or files-other/...)
        pdf_path: str | None = None
        m_pdf = re.search(
            r"(?:https?://[^/\s\)\"]+/)?((?:files|files-other)/[^\s\)\"]+\.pdf)",
            block,
            re.IGNORECASE,
        )
        if m_pdf:
            candidate = m_pdf.group(1)
            if (ROOT / candidate).exists():
                pdf_path = candidate

        # Extract arXiv ID
        arxiv_id: str | None = None
        m_arxiv = re.search(r"arxiv\.org/(?:abs|pdf)/([0-9]{4}\.[0-9]{4,5}(?:v\d+)?)", block)
        if m_arxiv:
            arxiv_id = m_arxiv.group(1)

        # Extract publisher URL (IEEE / ACM / Springer / OpenReview / Patent)
        publisher_url: str | None = None
        for label in ("IEEE", "ACM", "Springer", "Paper", "Patent", "Proquest"):
            m_pub = re.search(rf"\[{label}\]\((https?://[^\s\)]+)\)", block, re.IGNORECASE)
            if m_pub:
                publisher_url = m_pub.group(1)
                break

        # Determine year
        year: int | None = item["year_hdr"]
        if year is None:
            m_badge_yr = re.search(r"'(\d{2})\b", venue_tag)
            if m_badge_yr:
                year = 2000 + int(m_badge_yr.group(1))
        if year is None:
            m_text_yr = re.search(r"\b(20\d{2})\b", venue_line or block)
            if m_text_yr:
                year = int(m_text_yr.group(1))
        if year is None and pdf_path:
            m_pdf_yr = re.search(r"(\d{2})_", Path(pdf_path).stem)
            if m_pdf_yr:
                year = 2000 + int(m_pdf_yr.group(1))
        if year is None and arxiv_id:
            year = 2000 + int(arxiv_id[:2])

        category = section_map.get(item["section"], "other")

        # Build stable ID: prefer local pdf stem, then arxiv id, then tag+title slug
        if pdf_path:
            base_id = slugify(Path(pdf_path).stem, max_len=60)
        elif arxiv_id:
            base_id = f"arxiv_{arxiv_id.replace('.', '_')}"
        else:
            prefix = slugify(venue_tag, max_len=20)
            base_id = f"{prefix}_{slugify(title, max_len=36)}".strip("_")

        pub_id = base_id
        suffix = 2
        while pub_id in seen_ids:
            pub_id = f"{base_id}_{suffix}"
            suffix += 1
        seen_ids.add(pub_id)

        parsed.append(
            {
                "id": pub_id,
                "title": title,
                "venue_tag": venue_tag,
                "venue": venue_line,
                "authors": authors,
                "year": year,
                "early_access": item["early_access"],
                "category": category,
                "pdf_path": pdf_path,
                "arxiv_id": arxiv_id,
                "publisher_url": publisher_url,
                "source_line": item["line"],
            }
        )

    return parsed


def extract_pdfs_batch(pdf_paths: list[Path]) -> dict[str, dict[str, Any]]:
    """Extract per-page text for a list of PDF paths."""
    if not pdf_paths:
        return {}

    # 1) Try macOS PDFKit via JXA (fast, zero Python deps)
    if sys.platform == "darwin" and shutil.which("osascript"):
        def _run_jxa(batch: list[str]) -> dict[str, Any] | None:
            proc = subprocess.run(
                ["osascript", "-l", "JavaScript", "-e", JXA_EXTRACT_SCRIPT, "--", *batch],
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                try:
                    return json.loads(proc.stdout.strip())
                except json.JSONDecodeError:
                    return None
            return None

        results: dict[str, dict[str, Any]] = {}
        chunk_size = 20
        for i in range(0, len(pdf_paths), chunk_size):
            batch = [str(p.resolve()) for p in pdf_paths[i : i + chunk_size]]
            chunk_res = _run_jxa(batch)
            if chunk_res is not None:
                results.update(chunk_res)
                continue
            # Batch failed: retry individually so one bad PDF never spoils neighbors
            for p_str in batch:
                single_res = _run_jxa([p_str])
                if single_res is not None and p_str in single_res:
                    results[p_str] = single_res[p_str]
                else:
                    results[p_str] = {"error": "osascript PDFKit extraction failed"}
        return results

    # 2) Fallback: pypdf
    try:
        import pypdf  # type: ignore

        results = {}
        for p in pdf_paths:
            p_str = str(p.resolve())
            try:
                reader = pypdf.PdfReader(p_str)
                pages = [(page.extract_text() or "") for page in reader.pages]
                results[p_str] = {"page_count": len(pages), "pages": pages}
            except Exception as exc:  # noqa: BLE001
                results[p_str] = {"error": str(exc)}
        return results
    except ImportError:
        pass

    # 3) Fallback: pdftotext
    if shutil.which("pdftotext"):
        results = {}
        for p in pdf_paths:
            p_str = str(p.resolve())
            proc = subprocess.run(
                ["pdftotext", p_str, "-"],
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode == 0:
                pages = proc.stdout.split("\x0c")
                results[p_str] = {"page_count": len(pages), "pages": pages}
            else:
                results[p_str] = {"error": proc.stderr.strip() or "pdftotext failed"}
        return results

    raise RuntimeError(
        "No PDF text extractor available. Use macOS (built-in PDFKit), install `pypdf`, or install `pdftotext`."
    )


def normalize_pdf_text(text: str) -> str:
    """Fix common PDF text-extraction artifacts while keeping grant numbers intact."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u00ad", "")  # soft hyphen
    text = text.replace("\u2010", "-").replace("\u2011", "-").replace("\u2013", "-").replace("\u2014", "-")
    text = text.replace("\u00a0", " ")
    # Fix ligatures if any
    for k, v in {"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl"}.items():
        text = text.replace(k, v)
    return text


def clean_snippet(text: str) -> str:
    """Reflow hard line breaks inside an extracted acknowledgement paragraph."""
    # Join hyphenated words across line breaks, EXCEPT when preceded by a grant prefix/number
    # e.g. "sup-\nported" -> "supported", while "T45-\n401" stays "T45-401"
    def _join_hyphen(m: re.Match[str]) -> str:
        left, right = m.group(1), m.group(2)
        if re.search(r"\d$", left) or re.match(r"^\d", right):
            return f"{left}-{right}"
        return f"{left}{right}"

    text = re.sub(r"([A-Za-z0-9]+)-\s*\n\s*([A-Za-z0-9]+)", _join_hyphen, text)
    # Remove stray page numbers / conference headers on standalone lines
    cleaned_lines = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            continue
        if re.fullmatch(r"\d{1,3}", s):
            continue
        if re.match(r"^Authorized licensed use limited to:", s, re.IGNORECASE):
            continue
        if re.match(r"^This article has been accepted for publication in", s, re.IGNORECASE):
            continue
        if re.match(r"^Digital Object Identifier\s+10\.", s, re.IGNORECASE):
            continue
        cleaned_lines.append(s)
    joined = " ".join(cleaned_lines)
    joined = re.sub(r"\s+", " ", joined).strip()
    return joined


# Patterns for section headings and stop boundaries
ACK_HEADING_RE = re.compile(
    r"(?im)^[ \t]*(?:(?:[IVX]+|\d+|[A-Z])\.?[ \t]+|(?:\[\d+\][ \t]+)+)?"
    r"(?:ACKNOWLEDGE?MENTS?|FUNDING(?:\s+STATEMENT|\s+ACKNOWLEDGE?MENTS?)?)\b[:.\s—–-]*$"
)
ACK_INLINE_HEADING_RE = re.compile(
    r"(?im)^[ \t]*(?:(?:[IVX]+|\d+|[A-Z])\.?[ \t]+)?"
    r"(?:ACKNOWLEDGE?MENTS?|FUNDING(?:\s+STATEMENT)?)(?:\s*[:.—–-]\s+|\s+(?=(?:This|We|The|Research|Partially|Supported|Funded|Project|Grant)\b))(.+)$"
)
STOP_HEADING_RE = re.compile(
    r"(?im)^[ \t]*(?:"
    r"(?:(?:[IVX]+|\d+|[A-Z])\.?[ \t]+)?(?:REFERENCES|BIBLIOGRAPHY|APPENDIX|APPENDICES|BIOGRAPHY|BIOGRAPHIES|ETHICS\s+STATEMENT|REPRODUCIBILITY\s+STATEMENT|IMPACT\s+STATEMENT|DATA\s+AVAILABILITY|CONFLICT\s+OF\s+INTEREST|COMPETING\s+INTERESTS|AUTHOR\s+CONTRIBUTIONS|BROADER\s+IMPACT|LIMITATIONS)\b"
    r"|\[1\]\s+"
    r"|\[2\]\s+"
    r"|\b1\.\s+[A-Z][a-z]+,\s+[A-Z]"
    r"|Authorized licensed use limited to:"
    r"|Manuscript received\b"
    r")"
)

# Strict funding cue regex (used for Page 1 footnotes & tail fallback — avoids matching
# "memory access", "supported by framework", or author affiliation "AI Chip Center...")
FUNDING_SENTENCE_RE = re.compile(
    r"(?:"
    r"(?i:this\s*(?:work|research|paper|study|project)\s*(?:was|is|has\s*been)?\s*(?:partially\s*|partly\s*|generously\s*|jointly\s*)?(?:supported|funded|sponsored))"
    r"|(?i:project\s*(?:partially\s*)?(?:supported|funded|sponsored)\s*by)"
    r"|(?i:(?:supported|funded)\s*(?:in\s*part\s*|partially\s*|partly\s*)?by\s*(?:the\s*)?(?:Hong\s*Kong|Research\s*Grants?|RGC|NSFC|National\s*Natural|National\s*Science|NSF|SRC|DARPA|HKUST|ACCESS|InnoHK|ITF|MOST|Huawei|NVIDIA|Arm|Cadence|Synopsys|Google|Intel|Qualcomm|Guangdong|Shenzhen|Hubei|Ministry|Department|Foundation|Grant))"
    r"|(?i:research\s*grants?\s*council)"
    r"|\b(?:RGC|NSFC|InnoHK)\b"
    r"|(?i:National\s*Natural\s*Science\s*Foundation)"
    r"|(?i:Innovation\s*and\s*Technology\s*(?:Fund|Commission))"
    r"|(?i:\b(?:Grant|Project|Award|Contract)\s*(?:No\.?|Number|#)\s*[A-Z0-9-]{4,})"
    r"|(?i:\bunder\s*(?:Grant|Award|Contract|Project)\s*[A-Z0-9-]{4,})"
    r")"
)


def detect_preprint_pdf(pages: list[str], pub: dict[str, Any]) -> bool:
    """Heuristic: does this PDF look like an arXiv/preprint rather than camera-ready?"""
    if pub.get("category") == "preprint":
        return True
    first = normalize_pdf_text(pages[0]) if pages else ""
    # Official IEEE/ACM/Springer publisher stamps override citation mentions of arXiv on Page 1
    if re.search(
        r"(?:DOI:\s*10\.(?:1109|1145|1007)/|©\s*20\d{2}\s*(?:IEEE|ACM)|Authorized licensed use limited to:|ACM\s+Trans\.\s+Des\.\s+Autom\.)",
        first,
        re.IGNORECASE,
    ):
        return False
    if re.search(r"arXiv:\s*\d{4}\.\d{4,5}", first, re.IGNORECASE):
        return True
    if re.search(r"\bPreprint\.\s*Under review\b|\bUnder review as a conference paper\b", first, re.IGNORECASE):
        return True
    return False


def extract_acknowledgement_from_pages(pages: list[str]) -> tuple[str, str]:
    """Return (acknowledgement_text, extraction_method)."""
    norm_pages = [normalize_pdf_text(p) for p in pages]
    snippets: list[str] = []
    methods: list[str] = []

    # 1) Search all pages for explicit Acknowledgment(s) / Funding sections
    full_text = "\n\n".join(norm_pages)
    lines = full_text.splitlines()

    i = 0
    while i < len(lines):
        line = lines[i]
        m_hdr = ACK_HEADING_RE.match(line)
        m_inline = ACK_INLINE_HEADING_RE.match(line) if not m_hdr else None
        if m_hdr or m_inline:
            collected: list[str] = []
            if m_inline:
                collected.append(m_inline.group(1))
            j = i + 1
            char_budget = 2600
            blank_run = 0
            while j < len(lines) and sum(len(x) for x in collected) < char_budget:
                nxt = lines[j]
                if STOP_HEADING_RE.match(nxt):
                    break
                # Stop at a new numbered section heading (e.g. "VII. CONCLUSION" or "8 Conclusion")
                if collected and re.match(
                    r"^[ \t]*(?:[IVX]+\.|[0-9]+\.)[ \t]+[A-Z][A-Za-z\s]{2,40}$", nxt
                ):
                    break
                # Stop at IEEE author biography line (e.g. "Zhiyao Xie (Member, IEEE) received...")
                if collected and re.match(r"^[A-Z][a-z]+(?:\s+[A-Z][a-z-]+){1,3}\s*(?:\([^)]*IEEE[^)]*\))?\s+received\s+the\b", nxt):
                    break
                if not nxt.strip():
                    blank_run += 1
                    if blank_run >= 2 and collected:
                        break
                else:
                    blank_run = 0
                    collected.append(nxt)
                j += 1
            snippet = clean_snippet("\n".join(collected))
            # Filter false positives like TOC lines or 1-word captures
            if len(snippet) >= 25 and not re.match(r"^\.+\s*\d+", snippet):
                snippets.append(snippet)
                methods.append("section")
            i = j
            continue
        i += 1

    # 2) Search Page 1 (and Page 2 in case of long title) for footnote funding statements
    # (Very common in IEEE TCAD / TVLSI / ACM TODAES!)
    front_text = "\n".join(norm_pages[:2])
    front_lines = front_text.splitlines()
    for idx, ln in enumerate(front_lines):
        if FUNDING_SENTENCE_RE.search(ln):
            # Grab surrounding contiguous footnote lines
            start = idx
            while start > 0 and front_lines[start - 1].strip():
                prev = front_lines[start - 1].strip()
                if re.match(r"^(?:Abstract|Index Terms|Keywords|1\.|I\.|CCS Concepts|Additional Key Words)", prev, re.IGNORECASE):
                    break
                if re.search(r"(?:This work|This research|Manuscript received|Corresponding author|supported|funded|grant|award|Foundation|Council)", prev, re.IGNORECASE):
                    start -= 1
                else:
                    break
            end = idx + 1
            while end < len(front_lines) and len(" ".join(front_lines[start:end])) < 1400:
                nxt = front_lines[end].strip()
                if not nxt:
                    break
                if STOP_HEADING_RE.match(nxt) or re.match(
                    r"^(?:I\.|1\.|Abstract|Index Terms|Keywords|Digital Object Identifier|Permission to make digital|CCS Concepts|ACM Reference Format|Authors['’] (?:Contact Information|addresses))",
                    nxt,
                    re.IGNORECASE,
                ):
                    break
                if end > idx + 1 and re.search(r"\b(?:is with the|are with the|e-mail:|email:)\b", nxt, re.IGNORECASE) and not FUNDING_SENTENCE_RE.search(nxt):
                    break
                end += 1
            fn_snippet = clean_snippet("\n".join(front_lines[start:end]))
            m_tw = re.search(
                r"(This\s+(?:work|research|paper|study|project)\s+(?:was|is|has\s+been)\b.*)",
                fn_snippet,
                re.IGNORECASE,
            )
            if m_tw:
                fn_snippet = m_tw.group(1)
            fn_snippet = re.split(
                r"(?<=\.)\s+(?:[A-Z][a-z]+(?:\s+[A-Z]\.?)?\s+[A-Z][a-z-]+(?:\s*,\s*|\s+and\s+)[A-Z].*?\b(?:is|are)\s+with\s+the\b|Color\s+versions\s+of\s+one\s+or\s+more\b|Digital\s+Object\s+Identifier\b|Permission\s+to\s+make\s+digital\b|Authors['’]\s+(?:Contact\s+Information|addresses)\b)",
                fn_snippet,
                maxsplit=1,
            )[0].strip()
            if len(fn_snippet) >= 25:
                if not any(fn_snippet[:60].lower() in s.lower() or s[:60].lower() in fn_snippet.lower() for s in snippets):
                    snippets.append(fn_snippet)
                    methods.append("page1_footnote")
            break

    # 3) Fallback: if no snippet contains a real funding statement yet, search last 4 pages
    has_funding_signal = any(FUNDING_SENTENCE_RE.search(s) for s in snippets)
    if (not snippets or not has_funding_signal) and len(norm_pages) > 1:
        tail_text = "\n".join(norm_pages[-4:])
        tail_lines = tail_text.splitlines()
        for idx, ln in enumerate(tail_lines):
            if FUNDING_SENTENCE_RE.search(ln):
                start = idx
                end = min(len(tail_lines), idx + 12)
                chunk_lines = []
                for k in range(start, end):
                    cur_ln = tail_lines[k].strip()
                    if k > idx:
                        if STOP_HEADING_RE.match(tail_lines[k]):
                            break
                        # Stop at bibliography line like "Author Name. 2005. Title..."
                        if re.match(r"^[A-Z][a-z]+(?:\s+[A-Z][a-z-]+){1,2}\.\s+(?:19|20)\d{2}\.", cur_ln):
                            break
                        if re.match(r"^(?:[IVX]+\.|[0-9]+\.)\s+[A-Z]", cur_ln):
                            break
                    chunk_lines.append(tail_lines[k])
                cand = clean_snippet("\n".join(chunk_lines))
                if len(cand) >= 25:
                    if not any(cand[:50].lower() in s.lower() or s[:50].lower() in cand.lower() for s in snippets):
                        snippets.append(cand)
                        methods.append("tail_fallback")
                break

    combined = "\n\n".join(snippets).strip()
    method = "+".join(dict.fromkeys(methods)) if methods else "none"
    return combined, method


# Regex patterns for extracting grant IDs / recognizable fund identifiers
GRANT_PATTERNS = [
    # Hong Kong RGC TRS / CRF / AoE / RIF / STG / N_HKUST / JLFS / JLFSYSF / JLFS-YSF
    re.compile(r"(?<![A-Za-z0-9])(?:T\d{2}-\d{3}/\d{2}-[A-Z]|C\d{4}-\d{2}[A-Z]{1,2}|R\d{4}-\d{2}|AoE/[A-Z]-\d{3}/\d{2}|N_HKUST\d{3}/\d{2}|JLFS(?:-?YSF)?/[A-Z]-\d{3}/\d{2})(?![A-Za-z0-9])"),
    # Hong Kong RGC ECS / GRF 8-digit numbers (allow glued prefix like GRF16213422 or Grant26208723)
    re.compile(r"(?<!\d)(?:162|262|142|172|112|152)\d{5}(?!\d)"),
    # ITF / ITS / PRP / MHP / UIM / GHP / ITP / MRP codes
    re.compile(r"(?<![A-Za-z0-9])(?:ITS|PRP|MHP|UIM|GHP|ITP|MRP|BCT|SST|GSP)/\d{3}/\d{2}(?:[A-Z]{1,2})?(?![A-Za-z0-9])"),
    # HKUST internal / startup / FSE / FS / R9xxx / IGN / CSE
    re.compile(r"(?<![A-Za-z0-9])(?:R9\d{3}|FS\d{3}|IGN\d{2}[A-Z]{2}\d{2}|FSE\d{2}[A-Z]{2}\d{2}|CSE-\d+-\d{4})(?![A-Za-z0-9])"),
    # NSFC / Mainland China 8-digit (6xxxxxxx, 9xxxxxxx) / U-series / 202x... / Guangdong / Shenzhen
    re.compile(r"(?<!\d)(?:6[12345]\d{6}|92\d{6})(?!\d)"),
    re.compile(r"(?<![A-Za-z0-9])(?:U\d{2}A\d{5}|20\d{2}Y[A-Z]{2}\d{6}|20\d{2}[A-Z]{1,3}\d{3,8}|SL20\d{2}[A-Z0-9]+|(?:JCYJ|KQTD|KJZD)\d{6,}[A-Za-z0-9]*)(?![A-Za-z0-9])"),
    # US NSF / SRC / DARPA / MOST Taiwan codes
    re.compile(r"(?<![A-Za-z0-9])(?:CCF|CNS|SHF|IIP|ECCS|MRI|OAC|CISE|CAREER)[-\s]?\d{7}(?!\d)"),
    re.compile(r"(?<![A-Za-z0-9])(?:HR0011[-\dA-Z]+|FA8650[-\dA-Z]+|W911NF[-\dA-Z]+|MOST\s*\d{3}-\d{4}-[A-Z]-\d{3}-\d{3})(?![A-Za-z0-9])"),
    # SRC task numbers like 3104.001, 2810.021
    re.compile(r"(?<!\d)\d{4}\.\d{3}(?!\d)"),
]

# Explicit named programs/centers commonly acknowledged without a numeric code
NAMED_FUNDERS = [
    ("ACCESS-InnoHK", re.compile(r"ACCESS.{0,12}AI\s*Chip\s*Center|AI\s*Chip\s*Center\s*for\s*Emerging\s*Smart\s*Systems", re.IGNORECASE)),
    ("InnoHK", re.compile(r"InnoHK", re.IGNORECASE)),
    ("HKUST-Startup", re.compile(r"\bHKUST\b.*?\bstart[- ]?up\b|\bstart[- ]?up\b.*?\bHKUST\b", re.IGNORECASE)),
    ("Huawei", re.compile(r"\bHuawei\b", re.IGNORECASE)),
    ("NVIDIA", re.compile(r"\bNVIDIA\b", re.IGNORECASE)),
    ("Arm", re.compile(r"\bArm\s+(?:Ltd|Research|Inc)\b", re.IGNORECASE)),
    ("ByteDance", re.compile(r"\bByteDance\b", re.IGNORECASE)),
    ("Tencent", re.compile(r"\bTencent\b", re.IGNORECASE)),
    ("Alibaba", re.compile(r"\bAlibaba\b", re.IGNORECASE)),
    ("Qualcomm", re.compile(r"\bQualcomm\b", re.IGNORECASE)),
    ("Intel", re.compile(r"\bIntel\b", re.IGNORECASE)),
    ("Cadence", re.compile(r"\bCadence\b", re.IGNORECASE)),
    ("Synopsys", re.compile(r"\bSynopsys\b", re.IGNORECASE)),
    ("NSF", re.compile(r"\bNational\s+Science\s+Foundation\b|\bNSF\b")),
    ("SRC", re.compile(r"\bSemiconductor\s+Research\s+Corporation\b|\bSRC\b")),
    ("DARPA", re.compile(r"\bDARPA\b")),
    ("NSFC", re.compile(r"\bNSFC\b|National\s*Natural\s*Science\s*Foundation\s*of\s*China", re.IGNORECASE)),
    ("HK-RGC", re.compile(r"Research\s*Grants?\s*Council|\bHK\s*RGC\b|\bRGC\b|Hong\s+Kong\s+(?:S\.A\.R\.\s+)?General\s+Research\s+Fund", re.IGNORECASE)),
]


def load_grants_registry() -> list[dict[str, Any]]:
    if not GRANTS_FILE.exists():
        return []
    data = json.loads(GRANTS_FILE.read_text(encoding="utf-8"))
    return data.get("grants", [])


def extract_grants(ack_text: str, registry: list[dict[str, Any]]) -> list[str]:
    if not ack_text:
        return []
    found: list[str] = []

    # 1) Match configured canonical grants / aliases first
    for g in registry:
        gid = g["id"]
        aliases = [gid] + g.get("aliases", [])
        for al in aliases:
            if not al:
                continue
            if re.search(rf"(?<![A-Za-z0-9]){re.escape(al)}(?![A-Za-z0-9])", ack_text, re.IGNORECASE):
                if gid not in found:
                    found.append(gid)
                break

    # 2) Pattern-based grant code extraction
    for pat in GRANT_PATTERNS:
        for m in pat.finditer(ack_text):
            code = re.sub(r"\s+", "-", m.group(0).strip())
            # Skip if already represented by a canonical grant alias containing this code
            already = False
            for g in registry:
                if g["id"] in found and any(code.lower() == a.lower() for a in [g["id"]] + g.get("aliases", [])):
                    already = True
                    break
            if not already and code not in found:
                found.append(code)

    # 3) Catch generic "Grant/Project/Award No. XXXX" numbers not matched above
    for m in re.finditer(
        r"(?i)\b(?:Grant|Project|Award|Contract)\s*(?:No\.?|Number|#)\s*[:.]?\s*([A-Z0-9][A-Z0-9./-]{3,24})",
        ack_text,
    ):
        code = m.group(1).rstrip(".,;)")
        if len(code) >= 4 and any(ch.isdigit() for ch in code):
            # Skip if already captured or if an extracted numeric code is already inside it (e.g. GRF16213422 vs 16213422)
            already = any(code.lower() in f.lower() or f.lower() in code.lower() for f in found if any(c.isdigit() for c in f))
            if not already:
                found.append(code)

    # 4) Named programs/funders (only add ACCESS-InnoHK / HKUST-Startup / etc. as tags)
    for label, pat in NAMED_FUNDERS:
        if pat.search(ack_text):
            # Avoid adding broad "InnoHK" if "ACCESS-InnoHK" already matched
            if label == "InnoHK" and "ACCESS-InnoHK" in found:
                continue
            if label not in found:
                found.append(label)

    return found


def load_cache() -> dict[str, Any]:
    if not CACHE_FILE.exists():
        return {
            "schema_version": SCHEMA_VERSION,
            "generated_at": None,
            "source_file": "_includes/publications-records.md",
            "publications": [],
        }
    return json.loads(CACHE_FILE.read_text(encoding="utf-8"))


def save_cache(cache: dict[str, Any]) -> None:
    FUNDING_DIR.mkdir(parents=True, exist_ok=True)
    cache["schema_version"] = SCHEMA_VERSION
    cache["generated_at"] = now_iso()
    CACHE_FILE.write_text(
        json.dumps(cache, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def is_official_scope(pub: dict[str, Any]) -> bool:
    """Policy: only track non-patent publications that have a local PDF or official publisher link."""
    if pub.get("category") == "patent":
        return False
    return bool(pub.get("pdf_path")) or bool(pub.get("publisher_url"))


def match_cached_entry(
    pub: dict[str, Any],
    by_id: dict[str, dict[str, Any]],
    by_title: dict[str, dict[str, Any]],
    by_arxiv: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    if pub["id"] in by_id:
        return by_id[pub["id"]]
    tkey = pub["title"].lower().strip()
    if tkey in by_title:
        return by_title[tkey]
    if pub.get("arxiv_id") and pub["arxiv_id"] in by_arxiv:
        return by_arxiv[pub["arxiv_id"]]
    return None


def compute_freshness(
    live_pubs: list[dict[str, Any]],
    cache: dict[str, Any],
) -> dict[str, Any]:
    """Compare live publications & local PDFs against cached index."""
    cached_list = cache.get("publications", [])
    by_id = {p["id"]: p for p in cached_list}
    by_title = {p["title"].lower().strip(): p for p in cached_list}
    by_arxiv = {p["arxiv_id"]: p for p in cached_list if p.get("arxiv_id")}

    new_pubs: list[dict[str, Any]] = []
    new_local_pdfs: list[dict[str, Any]] = []
    changed_pdfs: list[dict[str, Any]] = []
    metadata_changed: list[dict[str, Any]] = []
    matched_cached_ids: set[str] = set()

    for pub in live_pubs:
        cached = match_cached_entry(pub, by_id, by_title, by_arxiv)
        if cached is None:
            new_pubs.append(pub)
            continue
        matched_cached_ids.add(cached["id"])

        pdf_path = pub.get("pdf_path")
        if pdf_path:
            live_hash = sha256_file(ROOT / pdf_path)
            if cached.get("source_type") != "local_pdf" or not cached.get("pdf_path"):
                new_local_pdfs.append(pub)
            elif cached.get("source_hash") != live_hash:
                changed_pdfs.append(pub)

        if (
            cached.get("category") != pub.get("category")
            or cached.get("venue_tag") != pub.get("venue_tag")
            or cached.get("title") != pub.get("title")
            or bool(cached.get("publisher_url")) != bool(pub.get("publisher_url"))
        ):
            metadata_changed.append(pub)

    removed_pubs = [p for p in cached_list if p["id"] not in matched_cached_ids]

    # Check PDFs in files/ that are not referenced in publications-records.md
    linked_pdfs = {p["pdf_path"] for p in live_pubs if p.get("pdf_path")}
    unlinked_pdfs = sorted(
        f"files/{p.name}"
        for p in (ROOT / "files").glob("*.pdf")
        if f"files/{p.name}" not in linked_pdfs
    )

    is_stale = bool(new_pubs or new_local_pdfs or changed_pdfs or metadata_changed or removed_pubs)
    return {
        "is_stale": is_stale,
        "new_pubs": new_pubs,
        "new_local_pdfs": new_local_pdfs,
        "changed_pdfs": changed_pdfs,
        "metadata_changed": metadata_changed,
        "removed_pubs": removed_pubs,
        "unlinked_pdfs": unlinked_pdfs,
    }


def fetch_arxiv_pdf(arxiv_id: str, dest: Path) -> bool:
    url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
    req = urllib.request.Request(url, headers={"User-Agent": "zhiyaoxie-funding-tool/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            dest.write_bytes(resp.read())
        return True
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def cmd_scan(args: argparse.Namespace) -> int:
    live_pubs = parse_publications()
    cache = load_cache()
    registry = load_grants_registry()

    cached_list = cache.get("publications", [])
    by_id = {p["id"]: p for p in cached_list}
    by_title = {p["title"].lower().strip(): p for p in cached_list}
    by_arxiv = {p["arxiv_id"]: p for p in cached_list if p.get("arxiv_id")}

    # Determine which local PDFs need extraction
    to_extract_local: list[tuple[int, Path]] = []
    to_fetch_arxiv: list[tuple[int, str]] = []
    new_records: list[dict[str, Any]] = []

    stats = {
        "reused": 0,
        "extracted_local": 0,
        "extracted_arxiv": 0,
        "missing_pdf": 0,
        "skipped_unofficial": 0,
        "not_applicable": 0,
        "manual_preserved": 0,
        "errors": 0,
    }

    for idx, pub in enumerate(live_pubs):
        cached = match_cached_entry(pub, by_id, by_title, by_arxiv)
        record = {
            "id": pub["id"],
            "title": pub["title"],
            "venue_tag": pub["venue_tag"],
            "venue": pub["venue"],
            "authors": pub["authors"],
            "year": pub["year"],
            "early_access": pub["early_access"],
            "category": pub["category"],
            "pdf_path": pub["pdf_path"],
            "arxiv_id": pub["arxiv_id"],
            "publisher_url": pub["publisher_url"],
            "source_type": "none",
            "source_hash": None,
            "is_preprint_version": pub["category"] == "preprint",
            "funding_confidence": "missing",
            "status": "missing_pdf",
            "extraction_method": "none",
            "acknowledgement_text": "",
            "grants": [],
            "manual_override": False,
            "notes": "",
            "extracted_at": None,
        }

        if pub["category"] == "patent":
            record["status"] = "not_applicable"
            record["funding_confidence"] = "not_applicable"
            stats["not_applicable"] += 1
            new_records.append(record)
            continue

        # Policy: skip arXiv-only / no-official-link entries unless manually overridden
        if not is_official_scope(pub) and not (cached and cached.get("manual_override")):
            record["status"] = "skipped_unofficial"
            record["funding_confidence"] = "out_of_scope"
            if cached and cached.get("notes"):
                record["notes"] = cached["notes"]
            stats["skipped_unofficial"] += 1
            new_records.append(record)
            continue

        # Preserve manual overrides unless --force
        if cached and cached.get("manual_override") and not args.force:
            for k in (
                "source_type",
                "source_hash",
                "is_preprint_version",
                "funding_confidence",
                "status",
                "extraction_method",
                "acknowledgement_text",
                "grants",
                "manual_override",
                "notes",
                "extracted_at",
            ):
                if k in cached:
                    record[k] = cached[k]
            # Still refresh grants extraction against updated registry if desired
            if record["acknowledgement_text"] and args.retag:
                record["grants"] = sorted(set(record["grants"]) | set(extract_grants(record["acknowledgement_text"], registry)))
            stats["manual_preserved"] += 1
            new_records.append(record)
            continue

        pdf_path = pub.get("pdf_path")
        if pdf_path:
            abs_pdf = ROOT / pdf_path
            live_hash = sha256_file(abs_pdf)
            if (
                cached
                and not args.force
                and cached.get("source_type") == "local_pdf"
                and cached.get("source_hash") == live_hash
            ):
                for k in (
                    "source_type",
                    "source_hash",
                    "is_preprint_version",
                    "funding_confidence",
                    "status",
                    "extraction_method",
                    "acknowledgement_text",
                    "grants",
                    "manual_override",
                    "notes",
                    "extracted_at",
                ):
                    if k in cached:
                        record[k] = cached[k]
                if args.retag:
                    record["grants"] = extract_grants(record["acknowledgement_text"], registry)
                stats["reused"] += 1
            else:
                record["source_type"] = "local_pdf"
                record["source_hash"] = live_hash
                if cached and cached.get("notes"):
                    record["notes"] = cached["notes"]
                to_extract_local.append((idx, abs_pdf))
        elif pub.get("arxiv_id"):
            arxiv_hash = f"arxiv:{pub['arxiv_id']}"
            if (
                cached
                and not args.force
                and cached.get("source_type") == "arxiv_pdf"
                and cached.get("source_hash") == arxiv_hash
            ):
                for k in (
                    "source_type",
                    "source_hash",
                    "is_preprint_version",
                    "funding_confidence",
                    "status",
                    "extraction_method",
                    "acknowledgement_text",
                    "grants",
                    "manual_override",
                    "notes",
                    "extracted_at",
                ):
                    if k in cached:
                        record[k] = cached[k]
                if args.retag:
                    record["grants"] = extract_grants(record["acknowledgement_text"], registry)
                stats["reused"] += 1
            elif args.fetch_arxiv:
                record["source_type"] = "arxiv_pdf"
                record["source_hash"] = arxiv_hash
                to_fetch_arxiv.append((idx, pub["arxiv_id"]))
            else:
                if cached and cached.get("notes"):
                    record["notes"] = cached["notes"]
                stats["missing_pdf"] += 1
        else:
            if cached and cached.get("notes"):
                record["notes"] = cached["notes"]
            stats["missing_pdf"] += 1

        new_records.append(record)

    # Batch extract local PDFs
    if to_extract_local:
        extracted = extract_pdfs_batch([p for _, p in to_extract_local])
        for idx, abs_pdf in to_extract_local:
            rec = new_records[idx]
            res = extracted.get(str(abs_pdf.resolve()), {})
            if "error" in res:
                rec["status"] = "extract_error"
                rec["notes"] = res["error"]
                stats["errors"] += 1
                continue
            pages = res.get("pages", [])
            ack_text, method = extract_acknowledgement_from_pages(pages)
            is_preprint = detect_preprint_pdf(pages, rec)
            rec["is_preprint_version"] = is_preprint
            rec["acknowledgement_text"] = ack_text
            rec["extraction_method"] = method
            rec["grants"] = extract_grants(ack_text, registry)
            rec["status"] = "extracted" if ack_text else "no_ack_found"
            rec["funding_confidence"] = (
                "preprint_incomplete_risk" if is_preprint else "camera_ready"
            )
            rec["extracted_at"] = now_iso()
            stats["extracted_local"] += 1

    # Optionally fetch and extract arXiv-only PDFs (stored only in tempdir)
    if to_fetch_arxiv:
        with tempfile.TemporaryDirectory(prefix="funding_arxiv_") as tmpdir:
            fetched_paths: list[tuple[int, Path]] = []
            for idx, aid in to_fetch_arxiv:
                dest = Path(tmpdir) / f"{aid}.pdf"
                if fetch_arxiv_pdf(aid, dest):
                    fetched_paths.append((idx, dest))
                else:
                    new_records[idx]["source_type"] = "none"
                    new_records[idx]["source_hash"] = None
                    new_records[idx]["status"] = "missing_pdf"
                    new_records[idx]["notes"] = f"Failed to download arXiv:{aid}"
                    stats["errors"] += 1

            if fetched_paths:
                extracted = extract_pdfs_batch([p for _, p in fetched_paths])
                for idx, tmp_pdf in fetched_paths:
                    rec = new_records[idx]
                    res = extracted.get(str(tmp_pdf.resolve()), {})
                    if "error" in res:
                        rec["status"] = "extract_error"
                        rec["notes"] = res["error"]
                        stats["errors"] += 1
                        continue
                    pages = res.get("pages", [])
                    ack_text, method = extract_acknowledgement_from_pages(pages)
                    rec["is_preprint_version"] = True
                    rec["acknowledgement_text"] = ack_text
                    rec["extraction_method"] = method
                    rec["grants"] = extract_grants(ack_text, registry)
                    rec["status"] = "extracted" if ack_text else "no_ack_found"
                    rec["funding_confidence"] = "preprint_incomplete_risk"
                    rec["extracted_at"] = now_iso()
                    stats["extracted_arxiv"] += 1

    cache["publications"] = new_records
    save_cache(cache)

    print(
        f"Scan complete ({len(new_records)} entries -> {CACHE_FILE.relative_to(ROOT)}):\n"
        f"  Reused unchanged cache : {stats['reused']}\n"
        f"  Extracted local PDFs   : {stats['extracted_local']}\n"
        f"  Extracted arXiv PDFs   : {stats['extracted_arxiv']}\n"
        f"  Manual overrides kept  : {stats['manual_preserved']}\n"
        f"  Missing local PDF      : {stats['missing_pdf']}\n"
        f"  Skipped (no PDF/link)  : {stats['skipped_unofficial']}\n"
        f"  Not applicable (patent): {stats['not_applicable']}\n"
        f"  Errors                 : {stats['errors']}"
    )
    return 0


def print_freshness_banner(
    freshness: dict[str, Any],
    cache_pubs: list[dict[str, Any]],
    year_range: tuple[int | None, int | None] = (None, None),
    stream: Any = sys.stderr,
) -> None:
    """Print freshness & preprint-completeness warnings before query output."""
    if freshness["is_stale"]:
        print("[STALE CACHE WARNING] Publications or local PDFs changed since last scan:", file=stream)
        if freshness["new_pubs"]:
            print(f"  - {len(freshness['new_pubs'])} new publication(s) not yet indexed:", file=stream)
            for p in freshness["new_pubs"][:5]:
                print(f"      * [{p['venue_tag']}] {p['title']}", file=stream)
        if freshness["new_local_pdfs"]:
            print(f"  - {len(freshness['new_local_pdfs'])} paper(s) now have a local PDF:", file=stream)
            for p in freshness["new_local_pdfs"][:5]:
                print(f"      * [{p['venue_tag']}] {p['title']} ({p['pdf_path']})", file=stream)
        if freshness["changed_pdfs"]:
            print(f"  - {len(freshness['changed_pdfs'])} local PDF(s) modified (e.g., preprint -> camera-ready):", file=stream)
            for p in freshness["changed_pdfs"][:5]:
                print(f"      * [{p['venue_tag']}] {p['title']} ({p['pdf_path']})", file=stream)
        if freshness["metadata_changed"]:
            print(f"  - {len(freshness['metadata_changed'])} paper(s) changed venue/category/title.", file=stream)
        if freshness["removed_pubs"]:
            print(f"  - {len(freshness['removed_pubs'])} cached entry(ies) no longer in publications-records.md.", file=stream)
        print("  -> Run `python3 _tools/funding.py scan` (or re-run query with `--refresh`) to update.\n", file=stream)

    # Check incomplete coverage within official scope (local PDF or official publisher link)
    y_min, y_max = year_range
    missing = []
    preprint_risk = []
    skipped_arxiv_only = 0
    skipped_no_link = 0
    for p in cache_pubs:
        if p.get("category") == "patent":
            continue
        if p.get("status") == "skipped_unofficial":
            if p.get("arxiv_id"):
                skipped_arxiv_only += 1
            else:
                skipped_no_link += 1
            continue
        yr = p.get("year")
        if y_min is not None and (yr is None or yr < y_min):
            continue
        if y_max is not None and (yr is None or yr > y_max):
            continue
        if p.get("status") == "missing_pdf":
            missing.append(p)
        elif p.get("is_preprint_version") and not p.get("manual_override"):
            preprint_risk.append(p)

    if missing or preprint_risk or skipped_arxiv_only or skipped_no_link:
        parts = []
        if missing:
            parts.append(f"{len(missing)} official-link paper(s) without local PDF")
        if preprint_risk:
            parts.append(f"{len(preprint_risk)} in-scope paper(s) indexed from preprint/arXiv version (may lack final camera-ready funding numbers)")
        if skipped_arxiv_only:
            parts.append(f"{skipped_arxiv_only} arXiv-only paper(s) NOT checked by policy")
        if skipped_no_link:
            parts.append(f"{skipped_no_link} paper(s) without PDF or official/arXiv link NOT checked")
        print(f"[COMPLETENESS NOTE] {'; '.join(parts)}. Run `python3 _tools/funding.py missing` to see which papers need manual checking.\n", file=stream)


def parse_year_range(spec: str | None) -> tuple[int | None, int | None]:
    if not spec:
        return (None, None)
    if "-" in spec:
        a, b = spec.split("-", 1)
        return (int(a) if a.strip() else None, int(b) if b.strip() else None)
    y = int(spec.strip())
    return (y, y)


def cmd_status(args: argparse.Namespace) -> int:
    live_pubs = parse_publications()
    cache = load_cache()
    freshness = compute_freshness(live_pubs, cache)
    pubs = cache.get("publications", [])

    if args.brief:
        if freshness["is_stale"]:
            parts = []
            for label, key in [
                ("new pub", "new_pubs"),
                ("new PDF", "new_local_pdfs"),
                ("changed PDF", "changed_pdfs"),
                ("metadata changed", "metadata_changed"),
                ("removed", "removed_pubs"),
            ]:
                if freshness[key]:
                    parts.append(f"{len(freshness[key])} {label}")
            print(
                f"Funding cache: STALE ({', '.join(parts)}) — run `python3 _tools/funding.py scan`."
            )
        else:
            extracted = sum(1 for p in pubs if p.get("status") in ("extracted", "verified"))
            missing = sum(1 for p in pubs if p.get("status") == "missing_pdf")
            skipped = sum(1 for p in pubs if p.get("status") == "skipped_unofficial")
            print(
                f"Funding cache: UP TO DATE ({len(pubs)} publications; {extracted} indexed, {missing} missing local PDF, {skipped} unofficial skipped)."
            )
        return 1 if (args.strict and freshness["is_stale"]) else 0

    counts: dict[str, int] = {}
    preprint_risk = 0
    skipped_arxiv_only = 0
    skipped_no_link = 0
    for p in pubs:
        st = p.get("status", "unknown")
        counts[st] = counts.get(st, 0) + 1
        if st == "skipped_unofficial":
            if p.get("arxiv_id"):
                skipped_arxiv_only += 1
            else:
                skipped_no_link += 1
        elif (
            p.get("is_preprint_version")
            and p.get("category") != "patent"
            and not p.get("manual_override")
        ):
            preprint_risk += 1

    print(f"Cache file   : {CACHE_FILE.relative_to(ROOT)} (last scan: {cache.get('generated_at') or 'never'})")
    print(f"Live entries : {len(live_pubs)} | Cached entries: {len(pubs)}")
    print(f"Freshness    : {'STALE (updates detected)' if freshness['is_stale'] else 'UP TO DATE'}")
    print("Status breakdown:")
    for k, v in sorted(counts.items()):
        print(f"  - {k}: {v}")
    print(f"In-scope preprint/arXiv-sourced (may lack final grant IDs): {preprint_risk}")
    print(f"Unchecked by policy: {skipped_arxiv_only} arXiv-only paper(s), {skipped_no_link} paper(s) without PDF/official/arXiv link")

    if freshness["is_stale"]:
        print("\nDetected changes since last scan:")
        for label, key in [
            ("New publications", "new_pubs"),
            ("Newly added local PDFs", "new_local_pdfs"),
            ("Modified local PDFs", "changed_pdfs"),
            ("Metadata/category changed", "metadata_changed"),
            ("Removed from publications-records.md", "removed_pubs"),
        ]:
            items = freshness[key]
            if items:
                print(f"  {label} ({len(items)}):")
                for it in items:
                    print(f"    * [{it.get('venue_tag', '')}] {it.get('title', '')}")

    if freshness["unlinked_pdfs"]:
        print(f"\nLocal PDFs in files/ not linked in publications-records.md ({len(freshness['unlinked_pdfs'])}):")
        for f in freshness["unlinked_pdfs"]:
            print(f"  - {f}")

    return 1 if (args.strict and freshness["is_stale"]) else 0


def expand_query_terms(term: str, registry: list[dict[str, Any]]) -> list[str]:
    """Expand a query term using `_funding/grants.json` aliases if it matches a known grant."""
    t_low = term.strip().lower()
    terms = [term.strip()]
    for g in registry:
        candidates = [g["id"], g.get("name", "")] + g.get("aliases", [])
        if any(t_low == c.lower() or (len(t_low) >= 4 and t_low in c.lower()) for c in candidates if c):
            for c in [g["id"]] + g.get("aliases", []):
                if c and c not in terms:
                    terms.append(c)
    return terms


def cmd_query(args: argparse.Namespace) -> int:
    live_pubs = parse_publications()
    cache = load_cache()
    freshness = compute_freshness(live_pubs, cache)

    if args.refresh and freshness["is_stale"]:
        scan_args = argparse.Namespace(force=False, fetch_arxiv=args.fetch_arxiv, retag=False)
        cmd_scan(scan_args)
        cache = load_cache()
        freshness = compute_freshness(live_pubs, cache)

    y_min, y_max = parse_year_range(args.year)
    registry = load_grants_registry()
    search_terms = expand_query_terms(args.term, registry)

    if not args.quiet:
        print_freshness_banner(
            freshness,
            cache.get("publications", []),
            year_range=(y_min, y_max),
            stream=sys.stderr,
        )

    matches: list[dict[str, Any]] = []
    for p in cache.get("publications", []):
        if p.get("category") == "patent" or p.get("status") == "skipped_unofficial":
            continue
        if args.peer_reviewed and p.get("category") != "peer_reviewed":
            continue
        yr = p.get("year")
        if y_min is not None and (yr is None or yr < y_min):
            continue
        if y_max is not None and (yr is None or yr > y_max):
            continue

        haystack_grants = " ".join(p.get("grants", [])).lower()
        haystack_ack = (p.get("acknowledgement_text") or "").lower()
        haystack_notes = (p.get("notes") or "").lower()
        combined = f"{haystack_grants}\n{haystack_ack}\n{haystack_notes}"

        if any(t.lower() in combined for t in search_terms):
            matches.append(p)

    if args.format == "json":
        print(
            json.dumps(
                {
                    "query": args.term,
                    "expanded_terms": search_terms,
                    "stale": freshness["is_stale"],
                    "count": len(matches),
                    "matches": matches,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0

    if args.format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["year", "venue_tag", "category", "title", "authors", "venue", "grants", "source_type", "is_preprint_version", "acknowledgement_text"])
        for m in matches:
            writer.writerow([
                m.get("year") or "",
                m.get("venue_tag") or "",
                m.get("category") or "",
                m.get("title") or "",
                m.get("authors") or "",
                m.get("venue") or "",
                "; ".join(m.get("grants", [])),
                m.get("source_type") or "",
                m.get("is_preprint_version"),
                m.get("acknowledgement_text") or "",
            ])
        sys.stdout.write(buf.getvalue())
        return 0

    if args.format == "md":
        print(f"### Publications acknowledging `{args.term}` ({len(matches)} found)\n")
        for idx, m in enumerate(matches, 1):
            flag = " *(preprint/arXiv source)*" if m.get("is_preprint_version") else ""
            print(f"{idx}. **{m['title']}** — {m['venue_tag']} ({m.get('year') or 'N/A'}){flag}")
            print(f"   - Authors: {m['authors']}")
            print(f"   - Venue: {m['venue']}")
            if m.get("grants"):
                print(f"   - Detected grants: {', '.join(m['grants'])}")
            if args.show_ack and m.get("acknowledgement_text"):
                print(f"   - Acknowledgement: > {m['acknowledgement_text']}")
        return 0

    # Default: readable text
    print(f"Query: {args.term} (terms: {', '.join(search_terms)}) -> {len(matches)} paper(s)\n")
    for idx, m in enumerate(matches, 1):
        flag = " [PREPRINT/ARXIV]" if m.get("is_preprint_version") else ""
        print(f"{idx}. [{m['venue_tag']}] {m['title']} ({m.get('year') or 'N/A'}){flag}")
        print(f"   Authors: {m['authors']}")
        print(f"   Venue  : {m['venue']}")
        print(f"   Source : {m.get('pdf_path') or m.get('arxiv_id') or 'manual'} | Grants: {', '.join(m.get('grants', [])) or '-'}")
        if args.show_ack and m.get("acknowledgement_text"):
            print(f"   Ack    : {m['acknowledgement_text']}")
        print()
    return 0


def cmd_list_grants(args: argparse.Namespace) -> int:
    live_pubs = parse_publications()
    cache = load_cache()
    freshness = compute_freshness(live_pubs, cache)
    y_min, y_max = parse_year_range(args.year)

    if not args.quiet:
        print_freshness_banner(
            freshness,
            cache.get("publications", []),
            year_range=(y_min, y_max),
            stream=sys.stderr,
        )

    counts: dict[str, list[dict[str, Any]]] = {}
    for p in cache.get("publications", []):
        if p.get("category") == "patent" or p.get("status") == "skipped_unofficial":
            continue
        if args.peer_reviewed and p.get("category") != "peer_reviewed":
            continue
        yr = p.get("year")
        if y_min is not None and (yr is None or yr < y_min):
            continue
        if y_max is not None and (yr is None or yr > y_max):
            continue
        for g in p.get("grants", []):
            counts.setdefault(g, []).append(p)

    registry = {g["id"]: g for g in load_grants_registry()}
    rows = sorted(counts.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    print(f"Grants detected across indexed publications ({len(rows)} unique):\n")
    for gid, papers in rows:
        desc = registry[gid]["name"] if gid in registry else ""
        years = sorted({p["year"] for p in papers if p.get("year")})
        yr_str = f"{years[0]}-{years[-1]}" if len(years) > 1 else (str(years[0]) if years else "")
        extra = f" — {desc}" if desc else ""
        print(f"  {len(papers):3d} paper(s) | {gid:24s} ({yr_str}){extra}")
    return 0


def cmd_missing(args: argparse.Namespace) -> int:
    cache = load_cache()
    pubs = cache.get("publications", [])

    missing_pdf = []
    no_ack = []
    preprint_only = []
    skipped_arxiv = []
    skipped_other = []

    for p in pubs:
        if p.get("category") == "patent":
            continue
        if p.get("status") == "skipped_unofficial":
            if p.get("arxiv_id"):
                skipped_arxiv.append(p)
            else:
                skipped_other.append(p)
            continue
        if p.get("status") == "missing_pdf":
            missing_pdf.append(p)
        elif p.get("status") == "no_ack_found":
            no_ack.append(p)
        if p.get("is_preprint_version") and not p.get("manual_override"):
            preprint_only.append(p)

    print(f"1. In-scope (official link) but missing local PDF ({len(missing_pdf)}):")
    for p in missing_pdf:
        src = p.get("publisher_url") or "official link"
        print(f"   - [{p['venue_tag']}] ({p.get('year') or '?'}) {p['id']} | {p['title']} [{src}]")

    print(f"\n2. In-scope PDF scanned but no acknowledgement text found ({len(no_ack)}):")
    for p in no_ack:
        print(f"   - [{p['venue_tag']}] ({p.get('year') or '?'}) {p['id']} | {p['title']} ({p.get('pdf_path') or p.get('publisher_url')})")

    print(f"\n3. In-scope papers indexed from preprint/arXiv version (may lack final camera-ready funding numbers) ({len(preprint_only)}):")
    for p in preprint_only:
        print(f"   - [{p['venue_tag']}] ({p.get('year') or '?'}) {p['id']} | {p['title']} [status={p['status']}, grants={', '.join(p.get('grants', [])) or 'none'}]")

    print(f"\n4. Unchecked by policy — arXiv-only papers ({len(skipped_arxiv)}):")
    for p in skipped_arxiv:
        print(f"   - [{p['venue_tag']}] ({p.get('year') or '?'}) {p['id']} | {p['title']} [arXiv:{p['arxiv_id']}]")

    print(f"\n5. Unchecked by policy — no local PDF, official link, or arXiv ({len(skipped_other)}):")
    for p in skipped_other:
        print(f"   - [{p['venue_tag']}] ({p.get('year') or '?'}) {p['id']} | {p['title']}")

    return 0


def cmd_set(args: argparse.Namespace) -> int:
    cache = load_cache()
    registry = load_grants_registry()
    pubs = cache.get("publications", [])
    target = next((p for p in pubs if p["id"] == args.paper_id), None)
    if target is None:
        print(f"Error: paper id `{args.paper_id}` not found in {CACHE_FILE.relative_to(ROOT)}.", file=sys.stderr)
        return 1

    if args.ack is not None:
        target["acknowledgement_text"] = args.ack.strip()
        target["extraction_method"] = "manual"
    if args.grants is not None:
        manual_grants = [g.strip() for g in args.grants.split(",") if g.strip()]
        target["grants"] = manual_grants
    elif args.ack is not None:
        target["grants"] = extract_grants(target["acknowledgement_text"], registry)

    if args.note is not None:
        target["notes"] = args.note
    if args.camera_ready:
        target["is_preprint_version"] = False
        target["funding_confidence"] = "manual_verified"
    elif args.verified:
        target["funding_confidence"] = "manual_verified"

    target["status"] = "verified" if (args.verified or args.camera_ready) else ("extracted" if target["acknowledgement_text"] else "no_ack_found")
    target["manual_override"] = True
    target["extracted_at"] = now_iso()

    save_cache(cache)
    print(f"Updated `{target['id']}` (status={target['status']}, grants={target['grants']}).")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Incremental publication funding acknowledgement cache & query tool."
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    p_scan = sub.add_parser("scan", help="Incrementally scan new/changed local PDFs and update cache.")
    p_scan.add_argument("--force", action="store_true", help="Re-extract all PDFs (including unchanged and manual overrides).")
    p_scan.add_argument("--fetch-arxiv", action="store_true", help="Also download & extract arXiv-only papers (PDFs are not saved to repo).")
    p_scan.add_argument("--retag", action="store_true", help="Re-run grant ID tagging on cached texts using _funding/grants.json.")
    p_scan.set_defaults(func=cmd_scan)

    p_status = sub.add_parser("status", aliases=["check"], help="Check freshness against publications-records.md and local PDFs.")
    p_status.add_argument("--strict", action="store_true", help="Exit with code 1 if cache is stale.")
    p_status.add_argument("--brief", action="store_true", help="Print a single-line summary.")
    p_status.set_defaults(func=cmd_status)

    p_query = sub.add_parser("query", help="Search publications acknowledging a grant, funder, or keyword.")
    p_query.add_argument("term", help="Grant number, alias, funder name, or keyword.")
    p_query.add_argument("--year", help="Single year (2025) or range (2024-2026).")
    p_query.add_argument("--peer-reviewed", action="store_true", help="Only include peer-reviewed publications.")
    p_query.add_argument("--format", choices=["text", "md", "json", "csv"], default="text")
    p_query.add_argument("--no-ack", dest="show_ack", action="store_false", default=True, help="Hide verbatim acknowledgement text.")
    p_query.add_argument("--refresh", action="store_true", help="Auto-scan newly added/changed local PDFs before querying.")
    p_query.add_argument("--fetch-arxiv", action="store_true", help="With --refresh, also fetch arXiv-only PDFs.")
    p_query.add_argument("-q", "--quiet", action="store_true", help="Suppress freshness/completeness banners on stderr.")
    p_query.set_defaults(func=cmd_query)

    p_list = sub.add_parser("list-grants", help="Summarize all detected grants and paper counts.")
    p_list.add_argument("--year", help="Single year (2025) or range (2024-2026).")
    p_list.add_argument("--peer-reviewed", action="store_true", help="Only include peer-reviewed publications.")
    p_list.add_argument("-q", "--quiet", action="store_true", help="Suppress banners on stderr.")
    p_list.set_defaults(func=cmd_list_grants)

    p_miss = sub.add_parser("missing", help="List papers missing PDFs, without detected acks, or from preprint/arXiv versions.")
    p_miss.add_argument("--include-preprints", action="store_true", default=True)
    p_miss.set_defaults(func=cmd_missing)

    p_set = sub.add_parser("set", help="Manually set or verify acknowledgement info for a paper ID.")
    p_set.add_argument("paper_id", help="Publication ID from _funding/acknowledgements.json.")
    p_set.add_argument("--ack", help="Verbatim acknowledgement text.")
    p_set.add_argument("--grants", help="Comma-separated canonical grant IDs.")
    p_set.add_argument("--note", help="Optional note.")
    p_set.add_argument("--verified", action="store_true", help="Mark as manually verified.")
    p_set.add_argument("--camera-ready", action="store_true", help="Mark as verified camera-ready (clears preprint risk).")
    p_set.set_defaults(func=cmd_set)

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
