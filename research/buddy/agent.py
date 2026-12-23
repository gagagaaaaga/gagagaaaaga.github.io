"""The agent: an LLM in a loop that picks its own next step, looks at the result, and picks again.

  gather()          the loop. Claude chooses: search, read, or finish.
  find_conflicts()  compares everything that was read and looks for disagreements.
  write_claims()    drafts the report as a list of small claims, each tied to exact quotes.

Claude decides; this program does the work and enforces the rules (how many sources, which
links are real, which quotes are real). verify.py then checks the draft before anyone sees it.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date
from html import escape
from typing import Callable
from urllib.parse import urlparse

from . import web
from .llm import Claude, LLMError, keep_inside, tagged

MIN_SOURCES, MAX_SOURCES = 5, 10
MAX_STEPS = 8
MAX_PER_SITE = 2
PAGE_LIMIT = 100_000  # characters of one page shown to Claude
WORKERS = 4

Log = Callable[[str], None]


@dataclass
class Evidence:
    """One exact quote from one source."""
    id: str
    source: int
    quote: str
    means: str


@dataclass
class Source:
    number: int
    url: str
    title: str
    site: str
    kind: str
    published: str
    gist: str
    text: str
    is_pdf: bool = False
    cut_short: bool = False
    evidence: list[Evidence] = field(default_factory=list)


@dataclass
class Notebook:
    """Everything the agent has found so far. This is its memory between steps."""
    question: str
    results: dict[str, dict] = field(default_factory=dict)  # "R1" -> {title, url, status}
    sources: list[Source] = field(default_factory=list)
    searches: list[str] = field(default_factory=list)
    invented_quotes: int = 0

    def evidence(self) -> dict[str, Evidence]:
        return {item.id: item for source in self.sources for item in source.evidence}

    def source(self, number: int) -> Source:
        return next(source for source in self.sources if source.number == number)


def shape(**properties) -> dict:
    """A JSON Schema for an object in which every field is required."""
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


TEXT = {"type": "string"}
TEXTS = {"type": "array", "items": TEXT}
CLAIM = shape(text=TEXT, evidence=TEXTS)


def list_of(item: dict) -> dict:
    return {"type": "array", "items": item}


# --- Step 1: the loop -------------------------------------------------------------------

DECIDE = f"""You are the planner of a research agent. Choose the single best next step toward answering the question.

- "search": give 1 to 3 web search queries. Use different angles, not rewordings. If the topic is debated, search for the
  other side too, so the report isn't one-sided.
- "read": give the ids (like R4) of up to 5 unread results worth opening. Prefer primary sources (studies, official
  statistics, the organization itself), then expert reviews and careful journalism. Avoid several pages that repeat one origin,
  and pick the publisher, PubMed or the organization itself over sites that copy their pages.
- "finish": only when at least {MIN_SOURCES} sources have been read and they cover the question from more than one independent origin.

At most {MAX_SOURCES} sources can be read in total. Put your reasoning in "why" as one short sentence for the user."""
DECISION = shape(why=TEXT, action={"type": "string", "enum": ["search", "read", "finish"]}, queries=TEXTS, read=TEXTS)

TAKE_NOTES = """Read this page and collect the evidence it offers on the question.

For each finding (at most 8, most important first) give:
- "quote": words copied exactly from the page, one to three full sentences in a row, long enough to make sense alone.
  Never shorten with "...", never join separate passages, never fix or change a word. A program looks the quote up in the page and
  discards it if it isn't there word for word.
- "means": one plain sentence on what the quote says about the question. Keep its limits (who, where, when, how sure).
Quote what this page itself found or concluded, not titles or notes in its reference list. If a quote reports someone else's work, say so in "means".
Include findings that go against the common view. If the page has nothing useful, set "useful" to false with no findings.
"kind" is what sort of source this is. "published" is the date shown on the page, or "" if none is shown.
"gist" is one sentence on what the page says about the question."""
NOTES = shape(useful={"type": "boolean"},
              kind={"type": "string", "enum": ["study", "official", "expert review", "reference", "news", "company", "blog or opinion", "other"]},
              published=TEXT, gist=TEXT, findings=list_of(shape(quote=TEXT, means=TEXT)))


def describe(book: Notebook, steps_left: int) -> str:
    """The notebook as text: what Claude sees before each decision."""
    lines = [f"Today is {date.today():%B %d, %Y}.", f"Question: {book.question}", f"Steps left: {steps_left}",
             f"Searches done: {'; '.join(book.searches) or 'none'}", "", f"Sources read ({len(book.sources)}):"]
    lines += [f"- {s.site}, {s.kind}, {tagged('source', (s.published or 'no date') + ': ' + s.gist)}" for s in book.sources] or ["- none"]
    lines.append("\nResults:")
    lines += [f"<result id={key} status=\"{escape(' '.join(item['status'].split()))}\">{escape(' '.join(item['title'].split())[:150])} | {escape(item['url'][:200])}</result>"
              for key, item in book.results.items()] or ["none yet"]
    return "\n".join(lines)


def count(number: int, thing: str) -> str:
    return f"{number} {thing}{'' if number == 1 else 's'}"


def site_of(url: str) -> str:
    return (urlparse(url).hostname or "").removeprefix("www.")


def run_searches(llm: Claude, book: Notebook, queries: list[str], log: Log) -> None:
    queries = [query.strip() for query in queries if query.strip() and query.strip() not in book.searches][:3]
    known = {item["url"] for item in book.results.values()}

    def attempt(query: str):
        try:
            return llm.search(query)
        except LLMError as error:
            return error

    with ThreadPoolExecutor(WORKERS) as pool:
        outcomes = list(pool.map(attempt, queries))
    if outcomes and not book.results and all(isinstance(outcome, LLMError) for outcome in outcomes):
        raise outcomes[0]  # nothing to go on, and Claude itself is probably unreachable
    for query, found in zip(queries, outcomes):
        if isinstance(found, LLMError):
            book.searches.append(f"{query} (failed)")
            log(f"The search \"{query}\" failed, so carrying on without it: {found}")
            continue
        book.searches.append(query)
        fresh = [item for item in found if item["url"] not in known]
        for item in fresh:
            known.add(item["url"])
            book.results[f"R{len(book.results) + 1}"] = {**item, "status": "unread"}
        log(f"Searched \"{query}\": {count(len(fresh), 'new result')}")


def study(llm: Claude, question: str, url: str) -> tuple[web.Page, dict, list[tuple[str, str]], int]:
    """Open one page and take notes. Only quotes that are really in the page survive."""
    page = web.open_page(url)
    notes = llm.ask(TAKE_NOTES, f"Question: {question}\n\n<page url=\"{escape(page.url)}\">\n{keep_inside(page.text[:PAGE_LIMIT])}\n</page>", NOTES, "low")
    real = []
    for finding in notes["findings"][:8]:
        spot = web.find_quote(finding["quote"], page.text)
        if spot:
            real.append((page.text[spot[0]:spot[1]], finding["means"]))  # keep the page's own characters
    return page, notes, real, len(notes["findings"][:8]) - len(real)


def read_pages(llm: Claude, book: Notebook, ids: list[str], log: Log) -> None:
    room = min(MAX_SOURCES - len(book.sources), 5)
    chosen: list[str] = []
    per_site: dict[str, int] = {}
    for source in book.sources:
        per_site[source.site] = per_site.get(source.site, 0) + 1
    for key in dict.fromkeys(ids):
        item = book.results.get(key)  # an id Claude made up simply isn't in the notebook
        if not item or item["status"] != "unread" or len(chosen) >= room:
            continue
        site = site_of(item["url"])
        if per_site.get(site, 0) >= MAX_PER_SITE:
            item["status"] = "skipped: enough from this site"
            continue
        per_site[site] = per_site.get(site, 0) + 1
        chosen.append(key)

    def attempt(key: str):
        try:
            return study(llm, book.question, book.results[key]["url"])
        except (web.PageError, LLMError) as error:
            return error

    with ThreadPoolExecutor(WORKERS) as pool:
        outcomes = list(pool.map(attempt, chosen))
    if outcomes and all(isinstance(outcome, LLMError) for outcome in outcomes):
        raise outcomes[0]  # Claude itself is unreachable, so trying other pages won't help
    for key, outcome in zip(chosen, outcomes):
        item = book.results[key]
        if isinstance(outcome, Exception):
            item["status"] = f"failed: {outcome}"
            log(f"Couldn't use {site_of(item['url'])}: {outcome}")
            continue
        page, notes, real, invented = outcome
        book.invented_quotes += invented
        if any(page.url == source.url or page.text == source.text for source in book.sources):
            item["status"] = "same page as another source"
            continue
        if not notes["useful"] or not real:
            item["status"] = "read, nothing usable"
            log(f"Read {site_of(page.url)}: nothing usable on this question")
            continue
        number = len(book.sources) + 1
        first = len(book.evidence()) + 1
        source = Source(number, page.url, page.title or item["title"], site_of(page.url), notes["kind"], notes["published"],
                        notes["gist"], page.text, page.is_pdf, len(page.text) > PAGE_LIMIT,
                        [Evidence(f"E{first + n}", number, words, means) for n, (words, means) in enumerate(real)])
        book.sources.append(source)
        item["status"] = "read"
        log(f"Read source {number}, {source.site}: {count(len(real), 'quote')} saved")


def gather(llm: Claude, question: str, log: Log) -> Notebook:
    """Search and read until there is enough to answer, or the step limit is reached."""
    book = Notebook(question)
    for step in range(MAX_STEPS):
        if len(book.sources) >= MAX_SOURCES:
            break
        decision = llm.ask(DECIDE, describe(book, MAX_STEPS - step), DECISION, "low")
        action = decision["action"]
        if action == "finish" and len(book.sources) >= MIN_SOURCES:
            break
        log(decision["why"])
        unread = [key for key, item in book.results.items() if item["status"] == "unread"]
        # Claude may only finish once the minimum is met, and can't read before it has searched.
        if action == "search" and decision["queries"] or not unread:
            run_searches(llm, book, decision["queries"] or [question], log)
        else:
            read_pages(llm, book, decision["read"] or unread[:5], log)
    if len(book.sources) < 2:
        raise LLMError(f"Only {count(len(book.sources), 'readable source')} turned up, so there is nothing to compare. "
                       "Try wording the question differently.")
    return book


# --- Steps 2 and 3: compare, then draft --------------------------------------------------

COMPARE = """Compare the evidence and list every point where sources really disagree: different numbers for the same thing, opposite
conclusions, or one source disputing another. Check each source against every other one.
A difference is not a conflict if the sources measure different things, places, groups or years and could both be right; leave
those out unless a reader would mistake them for a contradiction, and then say so in "why".
List each disagreement once: if the same finding clashes with several sources, make that one conflict with several sides. Give at most 5,
most important first.
For each conflict give a neutral "topic" (a few words, no verdict), at least two "sides" from different sources, and "why": one
sentence with the most likely reason they differ, worded as a possibility and without source numbers.
Each side's "text" names what that source says, and "evidence" lists the ids whose quotes say it. Return an empty list if there are none."""
CONFLICTS = shape(conflicts=list_of(shape(topic=TEXT, sides=list_of(CLAIM), why=TEXT)))

WRITE = """Write a research report that answers the question, using only the evidence below. You may not add anything you know from elsewhere.

Write it as claims. Each claim is one sentence making one point, with "evidence" listing the ids whose quotes prove it.
- A checker will read each claim beside its quotes and delete it if the quotes don't prove all of it. So never say more than the
  quotes do: keep "may", "in mice", "in 2019", "about"; don't turn a link into a cause; don't generalize from one group to everyone.
- Every number, in digits or in words, must appear in a quote you cite. Don't calculate new ones.
- Cite several sources for one claim only if each of them supports it.
- "short_answer": 2 to 4 claims that answer the question directly, including how settled it is.
- "sections": 2 to 5, each comparing what different sources found. Headings are short neutral topics, never findings.
- Where sources conflict (listed below), don't pick a side silently.
- "gaps": up to 3 things the question needs that this evidence doesn't answer. Describe what is missing, not facts.
Use plain, everyday words and explain technical terms."""
DRAFT = shape(short_answer=list_of(CLAIM), sections=list_of(shape(heading=TEXT, claims=list_of(CLAIM))), gaps=TEXTS)


def show_evidence(book: Notebook) -> str:
    parts = [f"Question: {book.question}"]
    for source in book.sources:
        parts.append(f"\nSource {source.number}: {tagged('source', source.title)} ({source.site}, {source.kind}, {tagged('note', source.published or 'no date')})")
        parts += [f"<quote id={item.id}>{escape(item.quote, quote=False)}</quote> means: {tagged('note', item.means)}"
                  for item in source.evidence]
    return "\n".join(parts)


def find_conflicts(llm: Claude, book: Notebook) -> list[dict]:
    return llm.ask(COMPARE, show_evidence(book), CONFLICTS, "high")["conflicts"]


def write_claims(llm: Claude, book: Notebook, conflicts: list[dict]) -> dict:
    listed = "\n".join("- " + tagged("note", f"{c['topic']}: " + " / ".join(side["text"] for side in c["sides"])) for c in conflicts) or "none found"
    return llm.ask(WRITE, f"{show_evidence(book)}\n\nConflicts between sources:\n{listed}", DRAFT, "medium")
