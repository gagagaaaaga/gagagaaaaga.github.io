# know.your.rights.

Live at https://gagagaaaaga.github.io/rights/.

Ask a question about your rights in plain words ("Can the police search my car?").
The answer explains what the right means, why Americans have it, and quotes the
official text with the document, the article or section, the printed page number,
the PDF page number and a link to that page of the official copy.

**Not legal advice.** It is a learning tool built on official documents.

## Documents searched

| Document | Source | Pages cited as |
| --- | --- | --- |
| The Constitution of the United States, As Amended (House Doc. 110-50) | govinfo.gov (U.S. Government Publishing Office) | booklet page, e.g. "page 13" |
| Civil Rights Act of 1964 (Pub. L. 88-352) | govinfo.gov, Statutes at Large | "78 Stat. 243" |
| Voting Rights Act of 1965 (Pub. L. 89-110) | govinfo.gov, Statutes at Large | "79 Stat. 437" |
| Americans with Disabilities Act of 1990 (Pub. L. 101-336) | govinfo.gov, Statutes at Large | "104 Stat. 355" |
| Declaration of Independence (transcription) | archives.gov (National Archives) | single page |

Every citation also gives the PDF page and links to `...pdf#page=N`.

### Websites this relies on

| Website | What for | Why it can be trusted |
| --- | --- | --- |
| www.govinfo.gov | the Constitution and the three Acts | run by the U.S. Government Publishing Office, the federal government's official publisher |
| www.archives.gov | the Declaration of Independence | run by the National Archives, which keeps the original |
| huggingface.co | the search model, never legal text or code | widely used host of open-source models |
| api.anthropic.com | only if you add your own Anthropic key | sends the question to Anthropic; the key stays in memory and is forgotten when the page closes |

The search software itself is in `vendor/transformers/`, so no code runs from other websites.

## How it works (RAG)

1. **Document processing** (`pipeline/build_corpus.py`). Downloads the PDFs and reads them
   page by page with pdfplumber. In the Constitution booklet the law is 10pt type and the
   footnotes and ratification history are 7-8pt, so font size separates text from editor's
   notes. The Statutes at Large are OCR'd scans with margin notes, so the script finds the
   main text column from the body type and keeps only words inside it, then corrects the
   scanning mistakes listed in `pipeline/scan_fixes.py` (each one checked against the page). It follows headings
   (ARTICLE, SECTION, AMENDMENT, TITLE, SEC.) to label each provision, then cuts provisions
   into chunks of up to ~900 characters on sentence boundaries with ~150 characters of
   overlap. Each chunk keeps its document, provision, printed pages, PDF pages and link.
   Output: `data/chunks.json` (631 chunks).
2. **Embeddings** (`pipeline/embed.mjs`). Each chunk, prefixed with its document and
   provision name, is turned into a 384-number vector by `Xenova/bge-small-en-v1.5`
   (8-bit ONNX, CLS pooling, normalized) using transformers.js. The plain-English guide
   (`data/guide.json`, 54 explainers) is embedded too: one vector for each explainer's
   meaning and one for each sample question.
3. **Vector store**. `data/vectors.bin` is a Float32 matrix (631 x 384) and
   `data/guide_vectors.bin` holds the guide vectors; `data/index.json` records the model and
   settings. GitHub Pages only serves static files, so the browser downloads these (~1 MB)
   and searches them itself with an exact scan, which takes milliseconds at this size.
4. **Retrieval** (`js/retrieve.js`). The browser embeds the question with the same model and
   the BGE query prefix, then scores every chunk:
   `0.55 x semantic cosine + 0.30 x best guide match for that provision + 0.15 x BM25 keywords`
   (each rescaled 0-1). It keeps at most 2 chunks per provision and returns the top 6. A provision
   asked for by name ("14th amendment", "Title VII", "section 703 of the Civil Rights Act") goes
   first. If the model can't load, keyword search still works, with a warning.
5. **Answer** (`js/app.js`). The best-matching explainer gives "What it means" and "Why it's
   your right"; "Where this comes from" quotes the retrieved official text with its citation.
   Weak matches get a warning, questions these documents do not cover say so and point
   somewhere useful, and anything else gets "No clear match". "What has changed since" and the
   note under a quote (`data/notes.json`) say when a law was later amended, repealed or limited
   by a court. Optionally, with the visitor's own
   Anthropic API key, Claude writes a short answer using only the retrieved passages and cites
   them by number.

The "why" explanations in `data/guide.json` are written for this site from well-known history;
the quoted passages are always the official text.

## Rebuild

```
cd rights/pipeline
npm ci                    # installs the exact versions in package-lock.json
python3 build_corpus.py   # needs pdfplumber and wordfreq
node embed.mjs
node eval.mjs             # 51 sample questions; checks the provision cited and the explainer shown
python3 make_audio.py     # optional: remake the voice walkthrough (needs kokoro-onnx, soundfile, ffmpeg)
```

`audio/` has a spoken walkthrough of all of this and its transcript (also on `how-it-works.html`).
`pipeline/make_audio.py` makes the recording from the transcript with Kokoro, an open-source
text-to-speech model that runs on your own computer (voice `af_heart`).
