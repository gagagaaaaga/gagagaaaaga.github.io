# Research buddy

An AI research agent, written in Python, that runs on your own PC. Ask it anything. It searches the web, reads 5 to 10
sources, compares them, points out where they conflict, and writes a report in which every claim links to the exact words that support it.

Listen to the lesson on how it works: https://gagagaaaaga.github.io/research/

## Set it up (once)

1. Install [Python 3.10 or newer](https://www.python.org/downloads/).
2. Give it a way to reach Claude. Pick one:
   - **Your Claude plan (Pro or higher).** Install [Claude Code](https://code.claude.com/docs/en/setup), then run `claude auth login`
     and approve in the browser. Questions count toward your plan's limits.
   - **An Anthropic API key**, paid per question. Set it as the `ANTHROPIC_API_KEY` environment variable. Never put a key in a
     file in this folder: the repository is public. If a key is set, the buddy uses it instead of your plan.
     To choose yourself, add `--backend claude-code` or `--backend api`.

## Use it

- **Windows:** double-click `start-research-buddy.bat`. It sets itself up the first time, then opens in your browser.
- **Any computer:** in this folder, run `pip install -r requirements.txt`, then `python -m buddy`.
- **Without the browser:** `python -m buddy "Does coffee raise blood pressure?"`

Click any sentence in a report to see the quote behind it. Reports are saved in `reports/` as a web page, Markdown and raw data.
That folder is never uploaded.

## How it works

| Part | File | What it does |
| --- | --- | --- |
| Search | `buddy/llm.py`, `buddy/web.py` | Gets real links from Claude's web search tool, downloads each page and pulls out its text |
| Agent | `buddy/agent.py` | A loop: Claude chooses to search, read or finish; Python does it and shows Claude the result |
| Verification | `buddy/verify.py` | Three checks on every claim. What fails is rewritten once, then removed |
| Report | `buddy/report.py` | Builds the report from the claims that passed. No AI at this step |
| Page | `buddy/server.py`, `buddy/page.html` | The page in your browser, reachable only from your own PC |

The three checks:

1. **The quote is real.** Code finds it word for word in the saved page text.
2. **The numbers match.** Every number in the claim, in digits or in words, must be in a quote it cites.
3. **The quote proves the claim.** A separate Claude call judges the claim against the quote and the text around it, without seeing your question.

## What it can't promise

- It proves that a source *says* something, not that the source is *right*.
- The judge in check 3 is an AI and can make mistakes. Click through before relying on anything important.
- Section headings, "Still unanswered" and the guesses about why sources differ are the agent's own words, not checked claims.
- Sites that need a login or block automated readers are skipped, and so is any page that takes over a minute to read.
- Text a page hides through a separate style sheet can still be read as if it were visible.

## Packages

`requirements.txt` lists exact versions with their fingerprints, so an altered download is refused. To update them, change `requirements.in`
if needed and run the command at the top of that file.

## Tests

`pip install pytest`, then `python -m pytest tests`. They feed the agent false citations, changed quotes and wrong numbers and check that
none reach the report. A scripted stand-in plays Claude, so they cost nothing.

The recording in `audio/` was made with `rights/pipeline/make_audio.py`, which runs the open-source Kokoro voice on your own computer.
