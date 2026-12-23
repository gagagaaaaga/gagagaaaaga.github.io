"""Turning checked claims into a report. Plain code, no AI, so nothing unchecked can slip in here."""
from __future__ import annotations

import json
import re
from dataclasses import asdict
from datetime import datetime
from html import escape
from pathlib import Path

from .agent import MIN_SOURCES, Notebook, count
from .web import link_to_quote

CSS = (Path(__file__).parent / "report.css").read_text(encoding="utf-8")
SCOPE_NOTE = "These look opposed but may both be right, because they cover different things."


def warnings(book: Notebook) -> list[str]:
    notes = []
    if len(book.sources) < MIN_SOURCES:
        notes.append(f"Only {count(len(book.sources), 'readable source')} could be found, fewer than the usual {MIN_SOURCES}. Treat this report with extra care.")
    for source in book.sources:
        if source.cut_short:
            notes.append(f"Source {source.number} is very long, so only the first part of it was read.")
    return notes


def check_summary(result: dict) -> str:
    c = result["counts"]
    parts = [f"{count(c['written'], 'claim')} written: {c['first_try']} passed the check as written, "
             f"{c['rewritten']} passed after being rewritten to match the source, {c['removed']} removed."]
    if c["citations_dropped"]:
        parts.append(f"{count(c['citations_dropped'], 'citation')} dropped for not supporting the claim.")
    if c["invented_quotes"]:
        parts.append(f"{count(c['invented_quotes'], 'quote')} thrown out while reading, because the words were not on the page.")
    return " ".join(parts)


def no_conflicts(book: Notebook) -> str:
    return f"The agent compared all {len(book.sources)} sources and found no confirmed conflicts between them."


def cited_sources(claim, book: Notebook) -> list[int]:
    evidence = book.evidence()
    return sorted({evidence[key].source for key in claim.evidence})


def plain(text: str) -> str:
    """Text from the web or from Claude, on one line, with nothing in it that Markdown would turn into a link, picture or code."""
    return re.sub(r"([\\`*_\[\]<>&~|#])", r"\\\1", " ".join(text.split()))


def to_markdown(book: Notebook, result: dict) -> str:
    say = lambda claim: f"{plain(claim.text)} " + "".join(f"[{n}]" for n in cited_sources(claim, book))
    out = [f"# {plain(book.question)}", "", f"*{datetime.now():%B %d, %Y}. {len(book.sources)} sources read.*", ""]
    out += [f"> {note}\n" for note in warnings(book)]
    out += ["## Short answer", ""] + ([f"- {say(c)}" for c in result["answer"]] or ["No direct answer survived the source check."]) + [""]
    out += ["## Where sources conflict", ""]
    for dispute in result["conflicts"]:
        out += [f"**{plain(dispute['topic'])}**", ""] + [f"- {say(side)}" for side in dispute["sides"]]
        if dispute["ruling"] == "different scope":
            out += ["", SCOPE_NOTE]
        out += ["", f"*Possible reason (the agent's guess, not from a source): {plain(dispute['why'])}*", ""]
    if not result["conflicts"]:
        out += [no_conflicts(book), ""]
    for section in result["sections"]:
        out += [f"## {plain(section['heading'])}", ""] + [f"- {say(c)}" for c in section["claims"]] + [""]
    if result["gaps"]:
        out += ["## Still unanswered", "", *[f"- {plain(gap)}" for gap in result["gaps"]], ""]
    out += ["## Sources and the exact words cited", ""]
    used = used_evidence(result)
    for source in book.sources:
        link = source.url.replace("<", "%3C").replace(">", "%3E")
        out.append(f"{source.number}. [{plain(source.title)}](<{link}>), {source.site}, {source.kind}, {plain(source.published or 'no date shown')}")
        out += [f"   > {plain(item.quote)}\n" for item in source.evidence if item.id in used] or ["   Read, but not cited.\n"]
    out += ["## How this was checked", "", check_summary(result), ""]
    out += [f"- Removed: \"{plain(claim.text)}\" ({plain(claim.problem)})" for claim in result["removed"]]
    return "\n".join(out) + "\n"


def used_evidence(result: dict) -> set[str]:
    claims = result["answer"] + [c for s in result["sections"] for c in s["claims"]] + [c for d in result["conflicts"] for c in d["sides"]]
    return {key for claim in claims for key in claim.evidence}


def to_html(book: Notebook, result: dict) -> str:
    """The report as a piece of HTML. Everything from the web or from Claude is escaped."""
    evidence = book.evidence()

    def say(claim) -> str:
        marks, proof = [], []
        for number in cited_sources(claim, book):
            source = book.source(number)
            marks.append(f"<b>{number}</b>")
            for item in (evidence[key] for key in claim.evidence if evidence[key].source == number):
                link = link_to_quote(source.url, item.quote, source.is_pdf)
                proof.append(f'<blockquote>{escape(item.quote)}<cite><a href="{escape(link)}" target="_blank" rel="noopener noreferrer">'
                             f'{number}. {escape(source.site)}: see it on the page</a></cite></blockquote>')
        return (f'<li><details class="claim"><summary>{escape(claim.text)} <span class="marks">{" ".join(marks)}</span></summary>'
                f'{"".join(proof)}</details></li>')

    claims = lambda items: f'<ul class="claims">{"".join(map(say, items))}</ul>'
    out = [f"<h1>{escape(book.question)}</h1>",
           f'<p class="meta">{datetime.now():%B %d, %Y}. {len(book.sources)} sources read. Click any sentence to see the exact words behind it.</p>']
    out += [f'<p class="warn">{escape(note)}</p>' for note in warnings(book)]
    out += ["<h2>Short answer</h2>", claims(result["answer"]) if result["answer"] else "<p>No direct answer survived the source check.</p>",
            "<h2>Where sources conflict</h2>"]
    for dispute in result["conflicts"]:
        note = f"<p>{SCOPE_NOTE}</p>" if dispute["ruling"] == "different scope" else ""
        out.append(f'<section class="conflict"><h3>{escape(dispute["topic"])}</h3>{claims(dispute["sides"])}{note}'
                   f'<p class="meta">Possible reason (the agent\'s guess, not from a source): {escape(dispute["why"])}</p></section>')
    if not result["conflicts"]:
        out.append(f"<p>{no_conflicts(book)}</p>")
    for section in result["sections"]:
        out += [f"<h2>{escape(section['heading'])}</h2>", claims(section["claims"])]
    if result["gaps"]:
        out.append(f"<h2>Still unanswered</h2><ul>{''.join(f'<li>{escape(gap)}</li>' for gap in result['gaps'])}</ul>")
    used = used_evidence(result)
    out.append('<h2>Sources</h2><ol class="sources">')
    for source in book.sources:
        cited = "" if any(item.id in used for item in source.evidence) else " Read, but not cited."
        out.append(f'<li><a href="{escape(source.url)}" target="_blank" rel="noopener noreferrer">{escape(source.title)}</a>'
                   f'<span class="meta"> {escape(source.site)}, {source.kind}, {escape(source.published or "no date shown")}.{cited}</span></li>')
    out.append(f"</ol><h2>How this was checked</h2><p>{escape(check_summary(result))}</p>")
    if result["removed"]:
        rows = "".join(f"<li>{escape(c.text)} <span class=\"meta\">{escape(c.problem)}</span></li>" for c in result["removed"])
        out.append(f"<details><summary>See the removed claims. Don't rely on these.</summary><ul>{rows}</ul></details>")
    return "\n".join(out)


def standalone(title: str, body: str) -> str:
    return (f'<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{escape(title)}</title>\n<style>\n{CSS}</style>\n</head>\n<body>\n<main class=\"report\">\n{body}\n</main>\n</body>\n</html>\n")


def save(book: Notebook, result: dict, folder: Path) -> Path:
    """Write the report as a web page, as Markdown, and as raw data. Returns the web page's path."""
    folder.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", book.question.lower()).strip("-")[:60].strip("-") or "report"
    base = folder / f"{datetime.now():%Y-%m-%d-%H%M%S}-{slug}"
    page = base.with_name(base.name + ".html")
    page.write_text(standalone(book.question, to_html(book, result)), encoding="utf-8")
    base.with_name(base.name + ".md").write_text(to_markdown(book, result), encoding="utf-8")
    data = {"notebook": asdict(book), "result": result}
    base.with_name(base.name + ".json").write_text(json.dumps(data, indent=1, default=asdict, ensure_ascii=False), encoding="utf-8")
    return page
