"""Start here.

  python -m buddy                      open the research buddy in your browser
  python -m buddy "your question"      answer one question in this window
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import agent, llm, report, verify

REPORTS = Path(__file__).resolve().parent.parent / "reports"


def research(question: str, claude: llm.Claude, log: agent.Log, folder: Path = REPORTS) -> tuple[Path, str]:
    """The whole job, start to finish. Returns the saved report's path and its HTML."""
    book = agent.gather(claude, question, log)
    log(f"Comparing {len(book.sources)} sources")
    conflicts = agent.find_conflicts(claude, book)
    log("Writing the report")
    draft = agent.write_claims(claude, book, conflicts)
    result = verify.verify(claude, book, draft, conflicts, log)
    path = report.save(book, result, folder)
    log(f"Done. {claude.calls} calls to Claude, {claude.input_tokens:,} tokens read, {claude.output_tokens:,} written")
    return path, report.to_html(book, result)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m buddy", description="An AI research agent that checks its own citations.")
    parser.add_argument("question", nargs="*", help="leave empty to use it in your browser")
    parser.add_argument("--backend", choices=["auto", "claude-code", "api"], default="auto", help="how to reach Claude")
    parser.add_argument("--model", default=llm.MODEL, help="which Claude model to use (default: %(default)s)")
    parser.add_argument("--port", type=int, default=8377)
    parser.add_argument("--no-browser", action="store_true", help="don't open a browser window")
    args = parser.parse_args()
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")  # older Windows consoles can't show every character
    try:
        claude = llm.connect(args.backend, args.model)
        if not args.question:
            from . import server
            server.run(lambda: llm.connect(args.backend, args.model), args.port, not args.no_browser)
            return
        path, _ = research(" ".join(args.question), claude, lambda line: print("-", line, flush=True))
        print(f"\n{path.with_suffix('.md').read_text(encoding='utf-8')}\nSaved to {path}")
    except llm.LLMError as error:
        sys.exit(f"Sorry: {error}")
    except KeyboardInterrupt:
        sys.exit("\nStopped.")


if __name__ == "__main__":
    main()
