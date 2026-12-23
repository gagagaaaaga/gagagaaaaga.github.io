"""Source verification: a claim is only printed if its quotes prove it.

Every claim has to pass three checks, in this order:
  1. The quote is real.      Code looks the quote up in the saved page text. No AI involved.
  2. The numbers match.      Code checks that every number in the claim is in a quote it cites.
  3. The quote proves it.    A second, separate Claude call acts as judge. It sees only the claim and the
                             quotes in their surrounding text, not the question or who wrote the claim.

A claim that fails gets one rewrite, then faces all three checks again. If it still fails, it is
removed and listed at the end of the report. Anything the judge doesn't clearly approve counts as a fail.
"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from decimal import Decimal
from html import escape

from .agent import TEXT, TEXTS, WORKERS, Log, Notebook, count, list_of, shape
from .llm import Claude, tagged
from .web import find_quote

BATCH = 6       # claims per judge call: few enough that each one gets real attention
AROUND = 500    # characters of page text shown on each side of a quote


@dataclass
class Claim:
    text: str
    evidence: list[str]
    passed: bool = False
    problem: str = ""
    original: str = ""  # the first wording, if it had to be rewritten
    dropped_citations: list[str] = field(default_factory=list)


JUDGE = """You are a strict fact checker. For each claim, decide whether the quotes cited for it prove it. Use only the quotes, with the
surrounding context to understand them. Your own knowledge doesn't count: a true claim that the quotes don't prove fails.

For each citation, "supports" is:
- "yes" if the quote on its own backs the claim or a clear part of it
- "no" if it is off topic, too vague, says something else, or says the opposite

"verdict" for the whole claim is:
- "supported": the citations marked yes, taken together, prove every part of it
- "overstated": the direction is right but the claim says more than the quotes (drops "may" or a limit on who, where or when, turns
  a link into a cause, makes one finding sound general)
- "unsupported": the quotes don't prove it
- "contradicted": the quotes or their context say otherwise
If you are unsure, it is not "supported". "problem" says in one sentence what goes beyond the quotes, or "" if supported."""
VERDICTS = shape(claims=list_of(shape(
    id=TEXT, citations=list_of(shape(id=TEXT, supports={"type": "string", "enum": ["yes", "no"]})),
    problem=TEXT, verdict={"type": "string", "enum": ["supported", "overstated", "unsupported", "contradicted"]})))

REPAIR = """These claims failed a fact check. Rewrite each one so that its quotes prove every word: narrow it, restore the limits the
quote states, or remove the part that isn't backed. Use only the quotes. Keep it to one plain sentence. List in "evidence" only ids shown
with that claim. If the quotes can't support anything useful, return "" as the text."""
REPAIRS = shape(claims=list_of(shape(id=TEXT, text=TEXT, evidence=TEXTS)))

REFEREE = """Each item below shows statements from different sources that were flagged as disagreeing. For each item decide:
- "conflict": they can't both be right as stated, or they reach opposite conclusions about the same thing
- "different scope": they look opposed but could both be right (different groups, years, places, definitions or amounts)
- "no conflict": they agree or are about different things"""
RULINGS = shape(items=list_of(shape(id=TEXT, ruling={"type": "string", "enum": ["conflict", "different scope", "no conflict"]})))

WORDS = {word: n for n, word in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen".split())}
WORDS |= {word: 10 * n for n, word in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
SCALES = {"hundred": 100, "thousand": 1000, "million": 10**6, "billion": 10**9}
NUMBER = re.compile(
    r"(?P<digits>\d+(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?:[ -](?P<scale>hundred|thousand|million|billion)\b)?"
    r"|\b(?P<word>(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)[ -](?:one|two|three|four|five|six|seven|eight|nine)\b"
    rf"|(?:{'|'.join(WORDS)})\b)(?:[ -](?P<word_scale>hundred|thousand|million|billion)\b)?", re.IGNORECASE)
COUNTED = re.compile(rf"\b({'|'.join(WORDS)})(?= (?:[\w-]+ ){{0,2}}(?:studies|trials|reviews|sources|reports|papers|articles)\b)",
                     re.IGNORECASE)


def numbers(text: str, generous: bool = False) -> set[str]:
    """Every number in the text, written one standard way: "1,200", "1200.0" and "1.2 thousand" all become "1200".

    Number words count too, so "nine in ten" needs a quote with both. "One" alone doesn't, since it is mostly
    used for "one study". Generous is for quotes: it also lists "one", and "5" for "5 million" (as in "5 to 6 million").
    """
    found = set()
    for match in NUMBER.finditer(text):
        if match["digits"]:
            value, scale = Decimal(match["digits"].replace(",", "")), match["scale"]
        else:
            value, scale = Decimal(sum(WORDS[word] for word in re.split("[ -]", match["word"].lower()))), match["word_scale"]
            if value == 1 and not scale and not generous:
                continue
        values = {value * SCALES[scale.lower()] if scale else value} | ({value} if generous else set())
        found |= {format(each, "f").rstrip("0").rstrip(".") if "." in format(each, "f") else format(each, "f") for each in values}
    return {number.lstrip("0") or "0" for number in found}


def check_by_code(claim: Claim, book: Notebook) -> str:
    """Checks 1 and 2. Returns what is wrong, or "" if nothing is."""
    known = book.evidence()
    claim.evidence = [key for key in dict.fromkeys(claim.evidence) if key in known]
    real = [key for key in claim.evidence if find_quote(known[key].quote, book.source(known[key].source).text)]
    claim.evidence = real
    if not real:
        return "It has no citation that exists."
    quotes = " ".join(known[key].quote for key in real)
    # "Two trials found..." may count the sources it cites, which no single quote would say.
    cited = len({known[key].source for key in real})
    text = COUNTED.sub(lambda match: match[0] if WORDS[match[1].lower()] != cited else "", claim.text)
    missing = numbers(text) - numbers(quotes, generous=True)
    if missing:
        return f"These numbers are not in the quotes it cites: {', '.join(sorted(missing))}."
    return ""


def in_context(book: Notebook, key: str) -> str:
    item = book.evidence()[key]
    text = book.source(item.source).text
    start, end = find_quote(item.quote, text) or (0, 0)
    safe = lambda part: escape(part, quote=False)
    return (f"<context id={key} source={item.source}>{safe(text[max(0, start - AROUND):start])}"
            f"<quote>{safe(text[start:end])}</quote>{safe(text[end:end + AROUND])}</context>")


def show(claims: list[Claim], book: Notebook, with_problem: bool = False) -> str:
    parts = []
    for number, claim in enumerate(claims):
        parts.append(f"\nClaim C{number}: {escape(' '.join(claim.text.split()), quote=False)}")
        if with_problem:
            parts.append(f"Why it failed: {tagged('note', claim.problem)}")
        parts += [in_context(book, key) for key in claim.evidence]
    return "\n".join(parts)


def in_batches(work, claims: list[Claim]) -> None:
    batches = [claims[at:at + BATCH] for at in range(0, len(claims), BATCH)]
    with ThreadPoolExecutor(WORKERS) as pool:
        list(pool.map(work, batches))


def check(llm: Claude, book: Notebook, claims: list[Claim]) -> None:
    """Run all three checks and mark each claim passed or not."""
    for claim in claims:
        claim.problem, claim.passed = check_by_code(claim, book), False

    def judge(batch: list[Claim]) -> None:
        verdicts = {v["id"]: v for v in llm.ask(JUDGE, show(batch, book), VERDICTS, "medium")["claims"]}
        for number, claim in enumerate(batch):
            verdict = verdicts.get(f"C{number}")
            if verdict is None:
                claim.problem = "The checker gave no verdict on it."
                continue
            approved = {c["id"] for c in verdict["citations"] if c["supports"] == "yes"}
            kept = [key for key in claim.evidence if key in approved]
            if verdict["verdict"] == "supported" and kept:
                claim.dropped_citations += [key for key in claim.evidence if key not in approved]
                claim.evidence = kept
                # Dropping a citation can take a number's only proof with it, so check the numbers again.
                claim.problem = check_by_code(claim, book)
                claim.passed = not claim.problem
            else:
                claim.problem = verdict["problem"] or f"The checker found it {verdict['verdict']}."

    in_batches(judge, [claim for claim in claims if not claim.problem])


def repair(llm: Claude, book: Notebook, claims: list[Claim]) -> None:
    def rewrite(batch: list[Claim]) -> None:
        fixes = {fix["id"]: fix for fix in llm.ask(REPAIR, show(batch, book, True), REPAIRS, "medium")["claims"]}
        for number, claim in enumerate(batch):
            fix = fixes.get(f"C{number}")
            if fix and fix["text"].strip():
                claim.original, claim.text = claim.text, fix["text"].strip()
                claim.evidence = [key for key in fix["evidence"] if key in claim.evidence]

    in_batches(rewrite, claims)


def verify(llm: Claude, book: Notebook, draft: dict, conflicts: list[dict], log: Log) -> dict:
    """Check the whole draft and return only what passed, plus a record of what didn't."""
    make = lambda items: [Claim(item["text"].strip(), item["evidence"]) for item in items]
    answer = make(draft["short_answer"])
    sections = [{"heading": s["heading"], "claims": make(s["claims"])} for s in draft["sections"]]
    disputes = [{**c, "sides": make(c["sides"])} for c in conflicts]
    everything = answer + [c for s in sections for c in s["claims"]] + [c for d in disputes for c in d["sides"]]

    log(f"Checking {count(len(everything), 'claim')} against their sources")
    check(llm, book, everything)
    failed = [claim for claim in everything if not claim.passed]
    first_try = len(everything) - len(failed)
    fixable = [claim for claim in failed if claim.evidence]
    if fixable:
        log(f"{count(len(failed), 'claim')} didn't pass, so rewriting to match the quotes")
        repair(llm, book, fixable)
        rewritten = [claim for claim in fixable if claim.original]
        check(llm, book, rewritten)
    removed = [claim for claim in everything if not claim.passed]
    log(f"{count(len(everything) - len(removed), 'claim')} passed, {len(removed)} removed")

    good = lambda claims: [claim for claim in claims if claim.passed]
    evidence = book.evidence()
    for dispute in disputes:
        dispute["sides"] = good(dispute["sides"])
    # A disagreement needs two proven sides from two different sources.
    disputes = [d for d in disputes
                if len(d["sides"]) > 1 and len({evidence[key].source for side in d["sides"] for key in side.evidence}) > 1]
    if disputes:
        listed = "\n".join(f"\nItem D{n}:\n" + "\n".join(f"- {tagged('note', side.text)}\n  {in_context(book, side.evidence[0])}"
                                                          for side in d["sides"]) for n, d in enumerate(disputes))
        rulings = {r["id"]: r["ruling"] for r in llm.ask(REFEREE, listed, RULINGS, "medium")["items"]}
        for number, dispute in enumerate(disputes):
            dispute["ruling"] = rulings.get(f"D{number}", "no conflict")
        disputes = [d for d in disputes if d["ruling"] != "no conflict"]
    return {
        "answer": good(answer),
        "sections": [{**s, "claims": good(s["claims"])} for s in sections if good(s["claims"])],
        "conflicts": disputes,
        "gaps": draft["gaps"][:3],
        "removed": removed,
        "counts": {"written": len(everything), "first_try": first_try,
                   "rewritten": len(everything) - first_try - len(removed), "removed": len(removed),
                   "citations_dropped": sum(len(c.dropped_citations) for c in everything),
                   "invented_quotes": book.invented_quotes},
    }
