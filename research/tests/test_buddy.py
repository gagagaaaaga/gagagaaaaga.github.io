"""Tests for the parts that keep the reports honest. A scripted stand-in plays Claude, so they are free to run.

  pip install pytest
  python -m pytest tests        (from the research folder)
"""
import json
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from buddy import agent, llm, report, verify, web
from buddy.__main__ import research
from buddy.server import make_server

FILLER = "This paragraph is ordinary background text that pads the page out to a realistic length. " * 6
PAGES = {
    "https://a.example/study": "In a trial of 1,200 adults, daily walkers slept 25 minutes longer than the control group.",
    "https://b.example/review": "Our review of 14 trials found no measurable effect of walking on sleep length in adults.",
    "https://c.example/health": "Walking in the evening may help some people fall asleep faster, but the evidence is limited.",
    "https://d.example/news": "Researchers said the link between walking and sleep was seen only in people over 60.",
    "https://e.example/guide": "Adults are advised to get at least 150 minutes of moderate activity each week.",
}


class FakeClaude(llm.Claude):
    """Answers each kind of request from a script, recognising it by its instructions."""

    def __init__(self, draft, conflicts=(), approve=lambda claim: True, repairs=None, notes=None):
        super().__init__()
        self.draft, self.conflicts, self.approve = draft, list(conflicts), approve
        self.repairs, self.notes, self.judged, self.asked = repairs or {}, notes, [], []

    def search(self, query):
        return [{"title": f"Page {url}", "url": url} for url in PAGES]

    def ask(self, instructions, material, schema, effort="medium"):
        self.asked.append(instructions)
        if instructions == agent.DECIDE:
            unread = [line.split("id=")[1].split()[0] for line in material.splitlines() if 'status="unread"' in line]
            action = "read" if unread else "finish" if "Sources read (5)" in material else "search"
            return {"why": "Next.", "action": action, "queries": ["walking and sleep"], "read": [*unread, "R99"]}
        if instructions == agent.TAKE_NOTES:
            quote = next(text for text in PAGES.values() if text in material)
            return self.notes(quote) if self.notes else {
                "useful": True, "kind": "study", "published": "", "gist": "g", "findings": [{"quote": quote, "means": "m"}]}
        if instructions == agent.COMPARE:
            return {"conflicts": self.conflicts}
        if instructions == agent.WRITE:
            return {"short_answer": self.draft, "sections": [], "gaps": []}
        blocks = [part for part in material.split("\nClaim ")[1:]]
        if instructions == verify.JUDGE:
            verdicts = []
            for block in blocks:
                key, text = block.split("\n")[0].split(": ", 1)
                self.judged.append(text)
                fine = self.approve(text)
                ids = [part.split()[0] for part in block.split("<context id=")[1:]]
                verdicts.append({"id": key, "citations": [{"id": i, "supports": "yes" if fine else "no"} for i in ids],
                                 "problem": "" if fine else "The quote doesn't say this.",
                                 "verdict": "supported" if fine else "unsupported"})
            return {"claims": verdicts}
        if instructions == verify.REPAIR:
            fixed = []
            for block in blocks:
                key, text = block.split("\n")[0].split(": ", 1)
                ids = [part.split()[0] for part in block.split("<context id=")[1:]]
                fixed.append({"id": key, "text": self.repairs.get(text, ""), "evidence": ids})
            return {"claims": fixed}
        if instructions == verify.REFEREE:
            return {"items": [{"id": "D0", "ruling": "conflict"}]}
        raise AssertionError("unexpected request")


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def open_page(url):
        return web.Page(url, f"Title of {url}", f"{FILLER}\n{PAGES[url]}\n{FILLER}{url}")
    monkeypatch.setattr(web, "open_page", open_page)


def claim(text, *evidence):
    return {"text": text, "evidence": list(evidence)}


def run(fake):
    log = []
    book = agent.gather(fake, "Does walking help sleep?", log.append)
    conflicts = agent.find_conflicts(fake, book)
    return book, verify.verify(fake, book, agent.write_claims(fake, book, conflicts), conflicts, log.append)


# --- Check 1: the quote is really on the page ---------------------------------------------

def test_quote_found_despite_curly_quotes_dashes_and_spacing():
    page = "He said \u201cthe risk\u00a0was about\n5\u20137 percent\u201d in adults."
    start, end = web.find_quote('"the risk was about 5-7 percent"', page)
    assert page[start:end].startswith("the risk") and page[start:end].endswith("percent")


@pytest.mark.parametrize("quote", [
    "the risk rose by 50 percent in adults",        # number changed
    "the risk rose by 5 percent in children",       # word changed
    "risk rose by 5 percent ... in adults",         # shortened
    "5 percent",                                    # too short to prove anything
])
def test_altered_quotes_are_rejected(quote):
    assert web.find_quote(quote, "In the study the risk rose by 5 percent in adults.") is None


@pytest.mark.parametrize("quote, page", [
    ("5 people in the trial recovered fully", "In all, 15 people in the trial recovered fully."),
    ("5 people in the trial recovered fully", "In all, 2.5 people in the trial recovered fully."),
    ("the number who recovered was 15", "We saw the number who recovered was 150 in total."),
    ("the share who recovered was 15", "We saw the share who recovered was 15.8 in total."),
])
def test_a_quote_cannot_cut_a_number_in_half(quote, page):
    assert web.find_quote(quote, page) is None


def test_invented_quote_never_becomes_evidence():
    notes = lambda real: {"useful": True, "kind": "study", "published": "", "gist": "g", "findings": [
        {"quote": real, "means": "m"}, {"quote": "Walking cures insomnia in every single adult we tested.", "means": "m"}]}
    book, _ = run(FakeClaude([claim("Walkers slept longer.", "E1")], notes=notes))
    assert book.invented_quotes == 5
    assert all("cures insomnia" not in item.quote for item in book.evidence().values())


# --- Checks 2 and 3: numbers, then the judge -----------------------------------------------

def test_claim_with_made_up_citation_is_removed():
    _, result = run(FakeClaude([claim("Walkers slept longer.", "E999")]))
    assert not result["answer"] and "no citation" in result["removed"][0].problem


def test_wrong_number_is_caught_by_code_even_if_the_judge_would_approve():
    fake = FakeClaude([claim("Walkers slept 45 minutes longer.", "E1")])
    _, result = run(fake)
    assert not result["answer"] and "45" in result["removed"][0].problem
    assert fake.judged == []  # it never got as far as the judge


def test_numbers_match_across_formats():
    assert verify.numbers("1,200 adults, 25.0 minutes, 007") == {"1200", "25", "7"}
    assert verify.numbers("in 2019, 14 trials") == {"2019", "14"}


def test_unsupported_claim_is_removed_and_reported():
    fake = FakeClaude([claim("Walkers slept longer in one trial.", "E1"), claim("Walking cures insomnia.", "E3")],
                      approve=lambda text: "cures" not in text)
    book, result = run(fake)
    assert [c.text for c in result["answer"]] == ["Walkers slept longer in one trial."]
    text = report.to_markdown(book, result)
    assert "cures" not in text.split("## How this was checked")[0]
    assert "Removed: \"Walking cures insomnia.\"" in text


def test_overstated_claim_is_rewritten_and_checked_again():
    fake = FakeClaude([claim("Walking makes people sleep faster.", "E3")],
                      approve=lambda text: "may" in text,
                      repairs={"Walking makes people sleep faster.": "Evening walking may help some people fall asleep faster."})
    _, result = run(fake)
    assert result["answer"][0].text.startswith("Evening walking may")
    assert result["counts"]["rewritten"] == 1 and len(fake.judged) == 2


def test_rewrite_that_still_fails_is_removed():
    fake = FakeClaude([claim("Walking cures insomnia.", "E3")], approve=lambda text: False,
                      repairs={"Walking cures insomnia.": "Walking fixes sleep."})
    _, result = run(fake)
    assert not result["answer"] and result["counts"]["removed"] == 1


def test_missing_verdict_counts_as_a_fail():
    class Silent(FakeClaude):
        def ask(self, instructions, *rest):
            return {"claims": []} if instructions == verify.JUDGE else super().ask(instructions, *rest)
    _, result = run(Silent([claim("Walkers slept longer.", "E1")]))
    assert not result["answer"]


def test_citation_that_does_not_support_the_claim_is_dropped_and_numbers_rechecked():
    class OneBadCitation(FakeClaude):
        def ask(self, instructions, *rest):
            if instructions != verify.JUDGE:
                return super().ask(instructions, *rest)
            return {"claims": [{"id": "C0", "problem": "", "verdict": "supported",
                                "citations": [{"id": "E1", "supports": "no"}, {"id": "E2", "supports": "yes"}]}]}
    _, result = run(OneBadCitation([claim("One review found no effect.", "E1", "E2")]))
    assert result["answer"][0].evidence == ["E2"]
    _, result = run(OneBadCitation([claim("Walkers slept 25 minutes longer.", "E1", "E2")]))
    assert not result["answer"]  # the only quote containing "25" was the one the judge threw out


# --- Conflicts ------------------------------------------------------------------------------

CONFLICT = {"topic": "Sleep length", "why": "They may have studied different groups.",
            "sides": [claim("One trial found walkers slept 25 minutes longer.", "E1"),
                      claim("A review of 14 trials found no effect.", "E2")]}


def test_conflict_is_reported_with_both_sides():
    book, result = run(FakeClaude([claim("Walkers slept longer.", "E1")], [CONFLICT]))
    text = report.to_markdown(book, result)
    assert "25 minutes longer. [1]" in text and "no effect. [2]" in text


def test_conflict_needs_two_proven_sides():
    fake = FakeClaude([claim("Walkers slept longer.", "E1")], [CONFLICT], approve=lambda text: "review" not in text)
    book, result = run(fake)
    assert result["conflicts"] == [] and "no confirmed conflicts" in report.to_markdown(book, result)


# --- The agent's rules ------------------------------------------------------------------------

def test_agent_reads_real_results_only_and_stops_with_enough_sources():
    book, _ = run(FakeClaude([claim("Walkers slept longer.", "E1")]))
    assert len(book.sources) == 5 and {s.url for s in book.sources} == set(PAGES)


def test_agent_cannot_finish_early():
    class Lazy(FakeClaude):
        def ask(self, instructions, *rest):
            if instructions == agent.DECIDE:
                return {"why": "Done.", "action": "finish", "queries": [], "read": []}
            return super().ask(instructions, *rest)
    assert len(agent.gather(Lazy([]), "Does walking help sleep?", lambda line: None).sources) == 5


def test_two_pages_per_site_at_most():
    book = agent.Notebook("q", {f"R{n}": {"title": "t", "url": f"https://same.example/{n}", "status": "unread"} for n in range(5)})
    for n in range(5):
        PAGES[f"https://same.example/{n}"] = f"Page number {n} says something about walking and sleep."
    try:
        agent.read_pages(FakeClaude([]), book, list(book.results), lambda line: None)
    finally:
        for n in range(5):
            del PAGES[f"https://same.example/{n}"]
    assert len(book.sources) == 2


# --- Web pages, Claude Code output, report and local page ---------------------------------------

def test_html_keeps_words_whole_and_drops_menus():
    title, text = web.html_to_text("<title>T</title><nav>Menu</nav><p>H<sub>2</sub>O is\n<b>wa</b>ter.</p><!-- not\nshown --><p>Next</p><script>x()</script>")
    assert title == "T" and text == "H2O is water.\nNext"


@pytest.mark.parametrize("url", ["http://127.0.0.1/", "http://192.168.1.1/admin", "http://[::1]/", "file:///etc/passwd", "ftp://x.example/"])
def test_private_addresses_are_refused(url):
    with pytest.raises(web.PageError):
        web.check_public(url)


def test_pubmed_is_read_through_its_service_but_cited_by_its_own_link(monkeypatch):
    monkeypatch.undo()  # use the real open_page here
    asked = []
    body = "1. J Test. 2005.\n\nEffect of coffee on\nblood pressure.\n\n" + "Systolic pressure rose\nby 1.22 mmHg. " * 20
    monkeypatch.setattr(web, "download", lambda url: asked.append(url) or (url, "text/plain", None, body.encode()))
    page = web.open_page("https://pubmed.ncbi.nlm.nih.gov/15834273/")
    assert "eutils" in asked[0] and "id=15834273&" in asked[0]
    assert page.url == "https://pubmed.ncbi.nlm.nih.gov/15834273/" and page.title == "Effect of coffee on blood pressure."
    assert web.find_quote("Systolic pressure rose by 1.22 mmHg.", page.text)


def test_links_are_cleaned_after_redirects():
    paper = "https://link.example/article/10.1/x"
    assert web.tidy_link(paper, paper + "?error=cookies_not_supported&code=1") == paper
    assert web.tidy_link("https://doi.example/1", "https://site.example:443/a?id=2") == "https://site.example/a?id=2"


def test_claude_code_output_is_understood(monkeypatch):
    monkeypatch.setattr(llm.shutil, "which", lambda name: "claude")
    links = [{"title": "A", "url": "https://a.example"}, {"title": "A again", "url": "https://a.example"}]
    result = {"type": "result", "is_error": False, "result": 'Here: ```json\n{"n": 1}\n```', "usage": {"input_tokens": 3, "output_tokens": 2}}
    for event in ({"type": "user", "tool_use_result": {"query": "q", "results": [{"content": links}, "text"]}, "message": {"content": []}},
                  {"type": "user", "message": {"content": [{"type": "tool_result", "content": f"Links: {json.dumps(links)}\n\nText"}]}}):
        output = "\n".join(map(json.dumps, [{"type": "system"}, event, result]))
        monkeypatch.setattr(llm.subprocess, "run", lambda *a, **k: llm.subprocess.CompletedProcess(a, 0, output, ""))
        claude = llm.ClaudeCode()
        assert claude.search("q") == [links[0]]
        assert claude.ask("i", "m", agent.shape(n={"type": "integer"})) == {"n": 1}
    monkeypatch.setattr(llm.subprocess, "run", lambda *a, **k: llm.subprocess.CompletedProcess(
        a, 1, json.dumps({"type": "result", "is_error": True, "result": "Please run /login"}), ""))
    with pytest.raises(llm.LLMError, match="login"):
        llm.ClaudeCode().search("q")


def test_report_escapes_text_from_the_web(tmp_path):
    fake = FakeClaude([claim("<img src=x onerror=alert()> walkers slept longer.", "E1")])
    path, html = research("Is <b>this</b> safe?", fake, lambda line: None, tmp_path)
    assert "<img" not in html and "<b>this" not in html and path.exists()
    assert json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))["result"]["answer"]
    assert "#:~:text=In%20a%20trial%20of%201%2C200" in html


def test_local_page_ignores_other_websites():
    server = make_server(lambda: None, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{server.server_address[1]}"

    def status(path, **headers):
        body = b'{"question": "hi"}' if path == "/ask" else None
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            return opener.open(urllib.request.Request(address + path, body, headers)).status
        except urllib.error.HTTPError as error:
            return error.code
    try:
        assert status("/") == 200 and status("/status") == 200
        assert status("/", Host="evil.example") == 403
        assert status("/ask", Origin="https://evil.example", **{"Content-Type": "application/json"}) == 403
        assert status("/ask", **{"Content-Type": "text/plain"}) == 403
        assert status("/ask", **{"Content-Type": "application/json"}) == 400  # allowed in, but the question is too short
    finally:
        server.shutdown()
