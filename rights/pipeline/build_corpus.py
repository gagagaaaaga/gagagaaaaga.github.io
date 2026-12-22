"""Step 1 of the know.your.rights. pipeline: document processing.

Downloads official PDFs (U.S. Government Publishing Office, govinfo.gov) and the
National Archives transcript of the Declaration of Independence, pulls the text
out page by page, works out which Article / Section / Amendment / Title each
line belongs to, and cuts the text into overlapping chunks that each remember
their document, provision, printed page number, PDF page number and a link.

Output: ../data/chunks.json (read by embed.mjs, then by the website).

Run:  pip install pdfplumber wordfreq
      python3 build_corpus.py            (downloads into ./sources/)
"""
from __future__ import annotations

import html
import json
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path

import pdfplumber
from wordfreq import zipf_frequency

from scan_fixes import FIXES, SPLIT_WORDS

HERE = Path(__file__).resolve().parent
SRC = HERE / "sources"
OUT = HERE.parent / "data" / "chunks.json"

# Each source: where it comes from, how printed page numbers relate to PDF pages.
SOURCES = [
    {
        "id": "constitution",
        "title": "The Constitution of the United States of America, As Amended",
        "short": "U.S. Constitution",
        "publisher": "U.S. Government Publishing Office (House Document 110-50)",
        "url": "https://www.govinfo.gov/content/pkg/CDOC-110hdoc50/pdf/CDOC-110hdoc50.pdf",
        "file": "CDOC-110hdoc50.pdf",
        "kind": "constitution",
        "pdf_pages": range(5, 38),  # historical note, Constitution, amendments, unratified
    },
    {
        "id": "civil-rights-act-1964",
        "title": "Civil Rights Act of 1964 (Public Law 88-352, 78 Stat. 241)",
        "short": "Civil Rights Act of 1964",
        "publisher": "U.S. Government Publishing Office, United States Statutes at Large",
        "url": "https://www.govinfo.gov/content/pkg/STATUTE-78/pdf/STATUTE-78-Pg241.pdf",
        "file": "STATUTE-78-Pg241.pdf",
        "kind": "statute",
        "first_stat_page": 241,
        "column_width": 312,
        "page_label": "78 Stat. {n}",
        "start": r"Public Law 88-352",
        "titles": {"I": "Voting Rights", "II": "Public Accommodations", "III": "Desegregation of Public Facilities",
                   "IV": "Desegregation of Public Education", "V": "Commission on Civil Rights",
                   "VI": "Nondiscrimination in Federally Assisted Programs", "VII": "Equal Employment Opportunity",
                   "VIII": "Registration and Voting Statistics", "IX": "Intervention and Procedure after Removal",
                   "X": "Community Relations Service", "XI": "Miscellaneous"},
        "stop": r"Approved July 2, 1964",
    },
    {
        "id": "voting-rights-act-1965",
        "title": "Voting Rights Act of 1965 (Public Law 89-110, 79 Stat. 437)",
        "short": "Voting Rights Act of 1965",
        "publisher": "U.S. Government Publishing Office, United States Statutes at Large",
        "url": "https://www.govinfo.gov/content/pkg/STATUTE-79/pdf/STATUTE-79-Pg437.pdf",
        "file": "STATUTE-79-Pg437.pdf",
        "kind": "statute",
        "first_stat_page": 437,
        "column_width": 312,
        "page_label": "79 Stat. {n}",
        "start": r"^Public Law 89-110$",
        "stop": r"Approved August 6, 1965",
    },
    {
        "id": "ada-1990",
        "title": "Americans with Disabilities Act of 1990 (Public Law 101-336, 104 Stat. 327)",
        "short": "Americans with Disabilities Act",
        "publisher": "U.S. Government Publishing Office, United States Statutes at Large",
        "url": "https://www.govinfo.gov/content/pkg/STATUTE-104/pdf/STATUTE-104-Pg327.pdf",
        "file": "STATUTE-104-Pg327.pdf",
        "kind": "statute",
        "first_stat_page": 327,
        "column_width": 303,
        "page_label": "104 Stat. {n}",
        "start": r"Public Law 101-336",
        "titles": {"I": "Employment", "II": "Public Services", "III": "Public Accommodations",
                   "IV": "Telecommunications", "V": "Miscellaneous Provisions"},
        "stop": r"^Approved July 26, 1990|LEGISLATIVE HISTORY",
    },
    {
        "id": "declaration",
        "title": "The Declaration of Independence: A Transcription",
        "short": "Declaration of Independence",
        "publisher": "U.S. National Archives and Records Administration",
        "url": "https://www.archives.gov/founding-docs/declaration-transcript",
        "file": "declaration-transcript.html",
        "kind": "html",
    },
]

CHUNK_CHARS = 900     # target size of one chunk
OVERLAP_CHARS = 150   # how much of the previous chunk is repeated at the start of the next

ROMAN = {v: i for i, v in enumerate(
    "I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX "
    "XXI XXII XXIII XXIV XXV XXVI XXVII".split(), start=1)}


def download(src: dict) -> Path:
    SRC.mkdir(exist_ok=True)
    path = SRC / src["file"]
    if not path.exists():
        print("downloading", src["url"], file=sys.stderr)
        req = urllib.request.Request(src["url"], headers={"User-Agent": "know-your-rights-builder"})
        with urllib.request.urlopen(req, timeout=120) as r:
            path.write_bytes(r.read())
    return path


def clean(text: str) -> str:
    """Tidy the characters of one line."""
    text = text.replace("\u2018\u2018", "\u201c").replace("\u2019\u2019", "\u201d")
    text = re.sub(r"\bS ECTION\b", "SECTION", text)
    return re.sub(r"\s+", " ", text).strip()


def is_word(w: str) -> bool:
    return zipf_frequency(w.lower(), "en") >= 1.5


def line_break(left: str, right: str, scanned: bool) -> tuple[int, str]:
    """How to join two printed lines: (characters to drop from the left line, separator).

    A word split over two lines is put back together ("free-" + "dom"), while a real
    hyphen is kept ("labor-" + "management"). The scanner that read the Statutes at Large
    often lost the hyphen completely ("de" + "fined"), so for scans we also join two
    fragments when together they make a word and at least one is not a common word itself.
    """
    a = re.search(r"([A-Za-z]+)(-?)$", left)
    b = re.match(r"[A-Za-z]+", right)
    if not a or not b:
        return 0, " "
    x, hyphen, y = a.group(1), a.group(2), b.group(0)
    if hyphen:
        if y[0].isupper() and not x.isupper():
            return 0, ""
        return (1, "") if is_word(x + y) or not (is_word(x) and is_word(y)) else (0, "")
    if not scanned or (y[0].isupper() and not x.isupper()):
        return 0, " "
    if (x.lower(), y.lower()) in SPLIT_WORDS:
        return 0, ""
    rare = min(zipf_frequency(x.lower(), "en"), zipf_frequency(y.lower(), "en"))
    if is_word(x + y) and rare < 3.3:
        return 0, ""
    return 0, " "


# ---------------------------------------------------------------- Constitution

def is_body(o) -> bool:
    """Main text is 10pt New Century Schoolbook (7.6pt = small caps in headings)."""
    if o.get("object_type") != "char":
        return True
    f = o["fontname"]
    return "NewCentury" in f and (o["size"] >= 9.5 or abs(o["size"] - 7.6) < 0.05)


def is_note(o) -> bool:
    """Footnotes and ratification history are 7-8pt."""
    if o.get("object_type") != "char":
        return True
    f = o["fontname"]
    return "NewCentury" in f and 6.9 <= o["size"] <= 8.1 and abs(o["size"] - 7.6) > 0.05


def constitution_lines(path: Path, src: dict):
    """Yield (pdf_page, printed_page, kind, line) for the GPO Constitution."""
    with pdfplumber.open(path) as pdf:
        for pn in src["pdf_pages"]:
            page = pdf.pages[pn - 1]
            printed = str(pn - 6) if pn >= 7 else {5: "v", 6: "vi"}[pn]
            for kind, filt in (("text", is_body), ("note", is_note)):
                txt = page.filter(filt).extract_text() or ""
                for line in txt.splitlines():
                    s = line.strip()
                    if not s or re.fullmatch(r"\(?[0-9ivx]+\)?", s):
                        continue
                    if re.fullmatch(r"(\d+ )?CONSTITUTION OF THE UNITED STATES( \d+)?", s):
                        continue
                    if re.fullmatch(r"(vi )?HISTORICAL NOTE", s) or s == "Continued":
                        continue
                    yield pn, printed, kind, s


def constitution_sections(path: Path, src: dict):
    """Group lines into provisions: Preamble, Article I Section 8, Amendment IV ..."""
    part = "historical"
    article = None
    label = "Historical Note"
    sections: list[dict] = []
    cur = None

    def start(new_label, key, kind):
        nonlocal cur
        cur = {"label": new_label, "key": key, "kind": kind, "lines": []}
        sections.append(cur)

    note_cur = {}
    for pn, printed, kind, line in constitution_lines(path, src):
        if kind == "note":
            if printed == "11":
                continue   # only the signers' names, in small capitals that do not extract
            # Small capitals in the notes lose all but their first letter.
            line = re.sub(r"^[\u201c\u2018]+S ?\.? ?(?=\d)", "\u201cSection ", line)
            line = re.sub(r"^[\u201c\u2018\"]+A( T)?( ?\u2014\.?)?$", "\u201cArticle \u2014", line)
            if re.fullmatch(r"(?:[A-Z] ?[.,]? ?)+", line):
                continue
            # Notes are attached to whatever provision is current on that page.
            k = f"notes-p{printed}"
            nc = note_cur.get(k)
            if nc is None:
                # Pages 29-31 print proposed amendments that did not become part of the Constitution.
                nc = {"label": "Proposed amendment, not part of the Constitution" if part == "unratified"
                      else f"Editor's notes and ratification history (page {printed})",
                      "key": k, "kind": "note", "lines": []}
                note_cur[k] = nc
                sections.append(nc)
            nc["lines"].append((pn, printed, line))
            continue

        if part == "historical" and line.startswith("WE THE PEOPLE"):
            part = "constitution"
            start("Preamble", "preamble", "text")
        elif part == "constitution" and line.startswith("ARTICLES IN ADDITION TO"):
            part = "amendments"
            start("Amendments: introduction", "amendments-intro", "text")
        elif line.startswith("PROPOSED AMENDMENTS TO THE CONSTITUTION NOT"):
            part = "unratified"
            start("Proposed amendments, not part of the Constitution", "unratified", "text")

        m = re.match(r"^ARTICLE \[?([IVX]+)\.?\]?\.?\s*(\d+)?$", line)
        if m and part == "constitution":
            article = m.group(1)
            start(f"Article {article}", f"art-{ROMAN[article]}", "text")
            continue
        if m and part == "amendments":
            n = ROMAN[m.group(1)]
            start(f"Amendment {m.group(1)}" + (" (Bill of Rights)" if n <= 10 else ""), f"amend-{n}", "text")
            continue
        m = re.match(r"^SECTION (\d+)\.\s*(.*)$", line)
        if m and part == "constitution" and article:
            start(f"Article {article}, Section {m.group(1)}", f"art-{ROMAN[article]}-sec-{m.group(1)}", "text")
            line = m.group(2)
            if not line:
                continue
        elif m and part == "amendments" and cur and cur["key"].startswith("amend-"):
            base = cur["key"].split(":")[0].split("-sec-")[0]
            n = base.split("-")[1]
            roman = [r for r, v in ROMAN.items() if v == int(n)][0]
            start(f"Amendment {roman}, Section {m.group(1)}", f"{base}-sec-{m.group(1)}", "text")
            line = m.group(2)
        line = line.replace("INWITNESSwhereofWehavehereuntosubscribedourNames", "In witness whereof We have hereunto subscribed our Names")
        line = line.replace("G . WASHINGTON", "Go. WASHINGTON").replace("Presid . and", "Presidt. and")
        if part == "constitution" and article == "VII" and line.startswith("done in Convention"):
            start("Article VII: signing and attestation", "signers", "text")
        if line.startswith("PROPOSAL AND RATIFICATION"):
            continue
        if cur is None:
            start(label, "historical", "text")
        cur["lines"].append((pn, printed, line))
    return sections


# ---------------------------------------------------------------- Statutes

def fix_scan(line: str, doc: str, page: int, used: set) -> str:
    """Correct known misreadings (scan_fixes.py) and "(bX2)" style misread brackets."""
    for i, (where, wrong, right) in enumerate(FIXES[doc]):
        if where in (None, page) and wrong in line:
            line = line.replace(wrong, right)
            used.add(i)
    # ")(" was often read as a capital X: 304(bX4) is 304(b)(4), 4.1.7(lXa) is 4.1.7(1)(a).
    fix = lambda m: m.group(0).replace("(lX", "(1X").replace("X", ")(")
    line = re.sub(r"\((?:[a-zA-Z0-9]{1,3}X)+[a-zA-Z0-9]{1,4}\)", fix, line)
    return line


def statute_lines(path: Path, src: dict):
    """Keep only the main text column; margin notes on scanned Statutes at Large pages are dropped."""
    started, used = False, set()
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages):
            words = page.extract_words(extra_attrs=["size"])
            # Margin notes ("Equal access.", "42 USC 12101") sit just outside the text
            # column. The column is justified and always the same width, so its right edge
            # is where most full lines end, and its left edge is one column width back.
            body = [w for w in words if w["size"] >= 8.05]
            if len(body) < 10:
                continue
            ends = {}
            for w in body:
                ends.setdefault(round(w["top"] / 6), []).append(w["x1"])
            votes = Counter(round(max(e) / 3) * 3 for e in ends.values() if len(e) >= 5)
            R = votes.most_common(1)[0][0]
            L = R - src["column_width"]
            # Allow a little slack for crooked scans; a long word that runs over the edge is
            # still body text when it clearly starts inside the column.
            keep = [w for w in words if w["size"] >= 7.6 and w["x0"] >= L - 6
                    and (w["x1"] <= R + 6 or w["x0"] <= R - 10)]
            keep.sort(key=lambda w: (w["top"], w["x0"]))
            rows = []
            for w in keep:
                if rows and abs(w["top"] - rows[-1][0]["top"]) <= 4:
                    rows[-1].append(w)
                else:
                    rows.append([w])
            text = "\n".join(" ".join(w["text"] for w in sorted(r, key=lambda w: w["x0"])) for r in rows)
            stat_page = src["first_stat_page"] + i
            lines = text.splitlines()
            if lines and re.search(r"STAT|PUBLIC LA", lines[0]):
                lines = lines[1:]   # running head
            for line in lines:
                s = fix_scan(line.strip(), src["id"], stat_page, used)
                if not s or not re.search(r"\w", s):
                    continue
                if not started:
                    if re.search(src["start"], s):
                        started = True
                    else:
                        continue
                if re.search(src["stop"], s):
                    unused = [f for k, f in enumerate(FIXES[src["id"]]) if k not in used]
                    if unused:
                        raise SystemExit(f"scan_fixes.py entries that match nothing: {unused}")
                    return
                yield i + 1, src["page_label"].format(n=stat_page), "text", s


def statute_sections(path: Path, src: dict):
    sections = []
    title = None
    cur = {"label": "Preamble and short title", "key": "intro", "kind": "text", "lines": []}
    sections.append(cur)
    for pn, printed, kind, line in statute_lines(path, src):
        mt = re.match(r"^TITLE\s+([IVX]+)\s*[-—–]+\s*(.*)$", line)
        # A heading inside quotation marks ("SEC. 102. ...) is the text of another law that
        # this Act is amending, so it stays part of the section that quotes it.
        ms = re.match(r"^SEC\.\s*(\d+)\.", line)
        if mt:
            title = mt.group(1)
            name = src.get("titles", {}).get(title, mt.group(2).title())
            cur = {"label": f"Title {title}: {name}".strip(": "), "key": f"title-{title}", "kind": "text", "lines": []}
            sections.append(cur)
        elif ms:
            sec = ms.group(1)
            if int(sec) < 100:
                title = None
            elif title or src.get("titles"):
                # In these Acts section numbers encode their title (SEC. 703 is in Title VII),
                # which is more reliable than OCR of the scanned TITLE headings.
                title = [r for r, v in ROMAN.items() if v == int(sec) // 100][0]
            tname = src.get("titles", {}).get(title)
            lab = (f"Title {title}" + (f" ({tname})" if tname else "") + ", " if title else "") + f"Section {sec}"
            cur = {"label": lab, "key": f"sec-{sec}", "kind": "text", "lines": []}
            sections.append(cur)
        cur["lines"].append((pn, printed, line))
    return sections


# ---------------------------------------------------------------- Declaration

def declaration_sections(path: Path, src: dict):
    raw = path.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"In Congress, July 4, 1776.*?Matthew Thornton", raw, re.S)
    body = m.group(0)
    paras = [html.unescape(re.sub(r"<[^>]+>", " ", p)) for p in re.split(r"</p>|<br\s*/?>", body)]
    paras = [re.sub(r"\s+", " ", p).strip() for p in paras if p.strip()]
    sections = []
    key_for = lambda p: ("signers" if p.startswith(("Georgia", "Column")) or "Button Gwinnett" in p
                         else "grievances" if p.startswith(("He has", "For ")) else "text")
    cur = None
    for p in paras:
        if p.startswith("We hold these truths"):
            k, lab = "rights", "Second paragraph: unalienable rights and the purpose of government"
        elif p.startswith("When in the Course"):
            k, lab = "preamble", "Opening paragraph"
        elif p.startswith(("He has", "For ")):
            k, lab = "grievances", "The list of grievances against the King"
        elif p.startswith("In every stage of these Oppressions") or p.startswith("Nor have We been wanting"):
            k, lab = "appeals", "Petitions for redress and appeals to the British people"
        elif p.startswith("We, therefore"):
            k, lab = "conclusion", "Conclusion: declaration of independence"
        elif "Button Gwinnett" in p or p.startswith(("Georgia", "Column", "Massachusetts", "Rhode", "Connecticut")):
            k, lab = "signers", "Signers"
        elif p.startswith(("In Congress", "The unanimous")):
            k, lab = "preamble", "Opening paragraph"
        else:
            k, lab = (cur["key"], cur["label"]) if cur else ("preamble", "Opening paragraph")
        if cur is None or cur["key"] != k:
            cur = {"label": lab, "key": k, "kind": "text", "lines": []}
            sections.append(cur)
        cur["lines"].append((1, "1", p))
    return sections


# ---------------------------------------------------------------- Chunking

def chunk_section(sec: dict):
    """Split one provision into ~CHUNK_CHARS pieces on sentence boundaries, keeping page spans."""
    # Join lines into running text, remembering exactly which page each character is on.
    text, owners = "", []
    for pn, printed, raw in sec["lines"]:
        line = clean(raw)
        if not line:
            continue
        if text:
            drop, sep = line_break(text, line, sec.get("scanned", False))
            if drop:
                text, owners = text[:-drop], owners[:-drop]
            line = sep + line
        text += line
        owners += [(pn, printed)] * len(line)
    if not text:
        return []
    sentences = re.split(r"(?<=[.;:])\s+(?=[A-Z\u201c(])", text)
    # A bare heading such as "SEC. 407." stays with the sentence it introduces.
    merged = []
    for s in sentences:
        if merged and len(merged[-1]) < 40:
            merged[-1] += " " + s
        else:
            merged.append(s)
    sentences = merged
    chunks = []
    pos = 0
    spans = []
    for s in sentences:
        spans.append((pos, pos + len(s), s))
        pos += len(s) + 1
    i = 0
    while i < len(spans):
        j, size = i, 0
        while j < len(spans) and (size + len(spans[j][2]) <= CHUNK_CHARS or j == i):
            size += len(spans[j][2]) + 1
            j += 1
        a, b = spans[i][0], spans[j - 1][1]
        body = text[a:b]
        pages = sorted(set(owners[a:b]), key=lambda x: x[0])
        chunks.append({"text": body, "pages": pages})
        if j >= len(spans):
            break
        # overlap: step back so the next chunk repeats ~OVERLAP_CHARS of context
        k, back = j, 0
        while k - 1 > i and back + len(spans[k - 1][2]) <= OVERLAP_CHARS:
            k -= 1
            back += len(spans[k][2]) + 1
        i = k
    return chunks


def main():
    out = []
    for src in SOURCES:
        path = download(src)
        if src["kind"] == "constitution":
            sections = constitution_sections(path, src)
        elif src["kind"] == "statute":
            sections = statute_sections(path, src)
        else:
            sections = declaration_sections(path, src)
        for sec in sections:
            sec["scanned"] = src["kind"] == "statute"
        n = 0
        for sec in sections:
            for c in chunk_section(sec):
                if len(c["text"]) < 40:
                    continue
                pdf_pages = sorted({p for p, _ in c["pages"]})
                printed = []
                for _, pr in c["pages"]:
                    if pr not in printed:
                        printed.append(pr)
                link = src["url"] + (f"#page={pdf_pages[0]}" if src["url"].endswith(".pdf") else "")
                out.append({
                    "id": f"{src['id']}:{sec['key']}:{n}",
                    "doc": src["id"],
                    "doc_title": src["title"],
                    "doc_short": src["short"],
                    "publisher": src["publisher"],
                    "provision": sec["label"],
                    "provision_key": sec["key"],
                    "kind": sec["kind"],
                    "printed_pages": printed,
                    "pdf_pages": pdf_pages,
                    "url": link,
                    "text": c["text"],
                })
                n += 1
        print(f"{src['short']}: {n} chunks from {len(sections)} sections", file=sys.stderr)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=0))
    print(f"wrote {len(out)} chunks to {OUT}", file=sys.stderr)


if __name__ == "__main__":
    main()
