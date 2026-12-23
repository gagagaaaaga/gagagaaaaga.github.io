// know.your.rights. — the website side of the RAG pipeline.
// 1. load the vector store (chunks.json + vectors.bin + guide)
// 2. turn the question into a vector with the same embedding model the index was built with
// 3. retrieve the closest passages (retrieve.js)
// 4. compose the answer: plain meaning + why it exists + quoted sources with page links
// 5. optional: send only those passages to Claude with the visitor's own API key
import { search, buildBM25, buildGuideBM25, guideMap } from './retrieve.js';

const TRANSFORMERS = new URL('../vendor/transformers/', import.meta.url).href;
const ANTHROPIC_API = 'https://api.anthropic.com/v1/messages?beta=true';
const KEY_STORE = 'kyr-anthropic-key';

const $ = (s) => document.querySelector(s);
const statusEl = $('#status');
const log = $('#log');
let store = null;
let meta = null;
let embedder = null;     // null until the model is ready
let embedFailed = false;
let sessionKey = '';      // kept in memory only: closing or reloading the page forgets it
const waiting = [];      // keyword-only answers to redo once the model is ready

const EXAMPLES = [
  'Can the police search my car without a warrant?',
  'Do I have to talk to the police?',
  'Do I have freedom of speech?',
  'Can my boss fire me because of my religion?',
  'Can a restaurant refuse to serve me because of my race?',
  'Why do we have rights at all?',
  'What rights do people with disabilities have at work?',
  'Can women vote? When did that start?',
];

// Earlier versions could save the key in the browser. Delete any saved copy.
try { localStorage.removeItem(KEY_STORE); } catch { /* storage is blocked, so nothing was saved */ }

function setStatus(t) { statusEl.textContent = t; }

async function loadStore() {
  const get = (f) => fetch('data/' + f).then((r) => { if (!r.ok) throw new Error(f); return r; });
  const [m, chunks, guide, notes, vec, gvec] = await Promise.all([
    get('index.json').then((r) => r.json()),
    get('chunks.json').then((r) => r.json()),
    get('guide.json').then((r) => r.json()),
    get('notes.json').then((r) => r.json()),
    get('vectors.bin').then((r) => r.arrayBuffer()),
    get('guide_vectors.bin').then((r) => r.arrayBuffer()),
  ]);
  meta = m;
  store = {
    chunks, guide, notes, dim: m.dim,
    vectors: new Float32Array(vec),
    guideVectors: new Float32Array(gvec),
    guideRows: m.guide_rows,
    bm25: buildBM25(chunks),
    guideBm25: buildGuideBM25(guide),
    gmap: guideMap(chunks, guide),
  };
  renderSources(chunks);
}

async function loadModel() {
  try {
    const { pipeline, env } = await import(TRANSFORMERS + 'transformers.min.js');
    env.allowLocalModels = false;
    env.backends.onnx.wasm.wasmPaths = TRANSFORMERS;
    embedder = await pipeline('feature-extraction', meta.model, { dtype: meta.dtype });
    setStatus(`Ready. Searching ${store.chunks.length} passages from ${new Set(store.chunks.map((c) => c.doc)).size} official documents.`);
  } catch (e) {
    embedFailed = true;
    console.warn('embedding model failed to load, using keyword search', e);
    setStatus('The meaning-based search model could not load, so answers use keyword search only.');
  }
  for (const w of waiting.splice(0)) await finish(w.question, w.art);
}

async function embedQuestion(q) {
  if (!embedder) return null;
  const t = await embedder([meta.query_prefix + q], { pooling: meta.pooling, normalize: meta.normalize });
  return t.data;
}

function renderSources(chunks) {
  const docs = new Map();
  for (const c of chunks) {
    if (!docs.has(c.doc)) docs.set(c.doc, { id: c.doc, title: c.doc_title, publisher: c.publisher, url: c.url.split('#')[0], n: 0 });
    docs.get(c.doc).n++;
  }
  const ul = $('#source-list');
  for (const d of docs.values()) {
    const li = document.createElement('li');
    const a = document.createElement('a');
    a.href = d.url; a.target = '_blank'; a.rel = 'noopener';
    a.textContent = d.title;
    const p = document.createElement('span');
    p.className = 'muted small';
    p.textContent = ` ${d.publisher}. ${d.n} passages. ${store.notes[d.id] || ''}`;
    li.append(a, p);
    ul.append(li);
  }
}

const span = (pages) => (pages.length > 1 ? `${pages[0]}-${pages[pages.length - 1]}` : `${pages[0]}`);

function pageText(c) {
  const pages = c.printed_pages;
  const isStat = pages[0].includes('Stat.');
  const label = isStat ? pages.join(', ') : (pages.length > 1 ? 'pages ' : 'page ') + span(pages);
  const pdf = c.url.endsWith('.pdf') || c.url.includes('.pdf#') ? ` (PDF page ${span(c.pdf_pages)})` : '';
  return label + pdf;
}

// What has changed since the quoted text was printed: a note for the provision if there is
// one, otherwise the note for the whole document.
function noteFor(c) {
  const key = Object.keys(store.notes).filter((k) => {
    const at = k.indexOf(':');
    const prov = k.slice(at + 1);
    return at > 0 && k.slice(0, at) === c.doc && (c.provision_key === prov || c.provision_key.startsWith(prov + '-'));
  }).sort((a, b) => b.length - a.length)[0];
  return c.kind === 'note' ? '' : store.notes[key] || store.notes[c.doc] || '';
}

function citeItem(r, n) {
  const c = r.chunk;
  const li = document.createElement('li');
  li.value = n;
  const head = document.createElement('div');
  head.className = 'cite-head';
  const strong = document.createElement('strong');
  strong.textContent = `${c.doc_short}, ${c.provision}`;
  const pg = document.createElement('span');
  pg.className = 'page';
  pg.textContent = pageText(c);
  head.append(strong, pg);
  const quote = document.createElement('blockquote');
  quote.textContent = c.text.length > 700 ? c.text.slice(0, 700).replace(/\s\S*$/, '') + ' ...' : c.text;
  const link = document.createElement('a');
  link.href = c.url; link.target = '_blank'; link.rel = 'noopener';
  link.className = 'src-link';
  link.textContent = c.url.includes('.pdf') ? `Open the official PDF at this page (${c.publisher})` : `Open the official text (${c.publisher})`;
  li.append(head, quote);
  const note = noteFor(c);
  if (note) {
    const p = document.createElement('p');
    p.className = 'cite-note small';
    p.textContent = `Note: ${note}`;
    li.append(p);
  }
  li.append(link);
  return li;
}

function renderAnswer(question, res, replaces) {
  const node = $('#answer-tpl').content.cloneNode(true);
  const art = node.querySelector('.answer');
  art.querySelector('.you').textContent = question;
  const g = res.guide;
  const gap = g?.kind === 'gap';
  const set = (sel, text) => { art.querySelector(sel).textContent = text; };
  if (g) {
    set('.a-title', g.title);
    set('.a-plain', g.plain);
    set('.a-why', g.why);
    if (gap) { set('.h-plain', 'Short answer'); set('.h-why', 'Where to look'); }
    if (g.kind === 'rule') set('.h-why', 'Why the rule exists');
  } else {
    art.querySelector('.h-plain').remove();
    art.querySelector('.h-why').remove();
    if (res.missing) {
      set('.a-title', 'There is no amendment with that number');
      set('.a-plain', 'The Constitution has 27 amendments. Try asking about one of those, or describe the right you have in mind.');
      set('.a-why', '');
    } else if (res.confidence === 'clear') {
      const c = res.results[0].chunk;
      set('.a-title', `${c.doc_short}, ${c.provision}`);
      set('.a-plain', 'This site has no plain-English explainer for this part, so here is the official text itself.');
      set('.a-why', '');
    } else {
      set('.a-title', 'No clear match in these documents');
      set('.a-plain', 'This question does not clearly match anything in the five documents searched here. It may be covered by a state or local law, a newer federal law or a court decision instead.');
      set('.a-why', 'Try asking about the right itself in different words. For your own situation, ask a lawyer or a legal aid office.');
    }
  }
  if (g?.now) set('.a-now', g.now);
  else { art.querySelector('.h-now').remove(); art.querySelector('.a-now').remove(); }

  const warn = art.querySelector('.a-warn');
  if (res.keywordOnly) {
    warn.textContent = embedFailed
      ? 'Heads up: the full search could not load, so this answer only matched words, not meaning. It may be about something else.'
      : 'Quick word match for now. This answer will update by itself when the full search finishes loading.';
  } else if (g && res.confidence === 'maybe') {
    warn.textContent = 'Heads up: this is the closest match in these documents, but your question may be about something they do not cover, such as a state or local law or a court decision. Check the quoted text, and ask a lawyer or legal aid office about your situation.';
  } else warn.remove();

  const main = art.querySelector('.cites:not(.more-cites)');
  const more = art.querySelector('.more-cites');
  // Passages count as the source of an answer only when the answer is about them.
  // Otherwise they stay folded away as "closest passages".
  const sourced = res.confidence === 'clear' && !g ? 2 : (g && (!gap || g.keys.length) ? 2 : 0);
  res.results.forEach((r, i) => (i < sourced ? main : more).append(citeItem(r, i + 1)));
  if (gap && sourced) set('.h-cites', 'Closest text in these documents');
  if (!sourced) {
    art.querySelector('.h-cites').remove();
    main.remove();
    set('.more summary', 'Show the closest passages anyway (they may not be related)');
  }
  if (res.results.length <= sourced) art.querySelector('.more').remove();
  if (replaces) replaces.replaceWith(art);
  else {
    log.append(art);
    art.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
  return art;
}

// ---------------------------------------------------------------- optional Claude answer
async function askClaude(body) {
  const res = await fetch(ANTHROPIC_API, {
    method: 'POST',
    headers: {
      'content-type': 'application/json',
      'x-api-key': sessionKey,
      'anthropic-version': '2023-06-01',
      'anthropic-beta': 'server-side-fallback-2026-07-01',
      'anthropic-dangerous-direct-browser-access': 'true', // the visitor's own key, sent from their own browser
    },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) throw Object.assign(new Error(data?.error?.message || 'request failed'), { status: res.status });
  return data;
}

async function claudeAnswer(question, res, art) {
  if (!sessionKey) return;
  const box = art.querySelector('.ai');
  const out = art.querySelector('.ai-text');
  box.hidden = false;
  out.textContent = 'Writing an answer from these passages...';
  const sources = res.results.map((r, i) => {
    const c = r.chunk;
    return `[${i + 1}] ${c.doc_title} | ${c.provision} | ${pageText(c)} | ${c.url}\n${c.text}${noteFor(c) ? `\n(Site note, not official text: ${noteFor(c)})` : ''}`;
  }).join('\n\n');
  const g = res.guide;
  const explainer = g ? `Site explainer, ${res.confidence === 'clear' ? 'matching this question' : 'which may or may not fit this question'} (background, not official text):\n` +
    [g.title, g.plain, g.why, g.now && `What has changed since: ${g.now}`].filter(Boolean).join('\n') : '';
  try {
    const msg = await askClaude({
      model: 'claude-opus-5-5',
      max_tokens: 2000,
      fallbacks: 'default',
      output_config: { effort: 'low' },
      system: 'You answer questions about rights and laws in the United States for the know.your.rights. website. ' +
        'Use only the numbered source passages and the site explainer you are given. In plain language, explain (1) what the right or rule is, ' +
        '(2) why it exists, and (3) exactly where it comes from, citing passages like [1] with their document, article or section, and page. ' +
        'If the passages do not answer the question, say so plainly. If a note says the text has changed since, say that too. Keep it under 200 words. You are not giving legal advice; ' +
        'suggest a lawyer or legal aid office for a personal situation.',
      messages: [{ role: 'user', content: `Question: ${question}\n\nSource passages:\n${sources}\n\n${explainer}` }],
    });
    if (msg.stop_reason === 'refusal') {
      out.textContent = 'Claude declined to answer this one. The passages below are still the official text.';
      return;
    }
    out.textContent = msg.content.filter((b) => b.type === 'text').map((b) => b.text).join('\n').trim();
  } catch (e) {
    out.textContent = `Could not get an answer from Claude (${e?.status || ''} ${e?.message || e}). The passages below are still the official text.`;
  }
}

// ---------------------------------------------------------------- wiring
async function ask(question) {
  question = question.trim();
  if (!question) return;
  $('#q').value = '';
  if (!store) setStatus('Still loading the documents. Your answer will appear in a moment...');
  if (!(await storeReady)) return;
  await finish(question);
}

// Answer a question, or redo an earlier keyword-only answer in place.
async function finish(question, art) {
  if (!art) setStatus('Searching...');
  let qv = null;
  try {
    qv = await embedQuestion(question);
  } catch (e) {
    console.warn('could not embed the question, using keyword search', e);
    embedFailed = true;
  }
  const res = search(qv, question, store, { k: 6 });
  res.keywordOnly = !qv;
  const shown = renderAnswer(question, res, art);
  if (qv) { embedFailed = false; setStatus('Ready.'); }
  else setStatus(embedFailed ? 'Keyword search only.' : 'Answered with keyword search while the meaning-based model finishes loading.');
  // Wait for the full search before spending the visitor's API credit.
  if (qv || embedFailed) await claudeAnswer(question, res, shown);
  else waiting.push({ question, art: shown });
}

function initSettings() {
  const panel = $('#settings');
  const btn = $('#settings-btn');
  const keyIn = $('#api-key');
  const status = $('#key-status');
  status.textContent = 'Claude answers are off.';
  btn.addEventListener('click', () => {
    panel.hidden = !panel.hidden;
    btn.setAttribute('aria-expanded', String(!panel.hidden));
  });
  $('#save-key').addEventListener('click', () => {
    sessionKey = keyIn.value.trim();
    status.textContent = sessionKey ? 'Claude answers are on until you close or reload this page.' : 'Claude answers are off.';
  });
  $('#clear-key').addEventListener('click', () => {
    sessionKey = ''; keyIn.value = '';
    status.textContent = 'Key forgotten. Claude answers are off.';
  });
}

function initChips() {
  const box = $('#chips');
  for (const q of EXAMPLES) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'chip';
    b.textContent = q;
    b.addEventListener('click', () => ask(q));
    box.append(b);
  }
}

$('#ask').addEventListener('submit', (e) => { e.preventDefault(); ask($('#q').value); });
const storeReady = loadStore().then(() => {
  setStatus('Loading the meaning-based search model (about 34 MB, only the first time)... You can already ask: keyword search works now.');
  loadModel();
  return true;
}).catch((e) => {
  setStatus('Could not load the search index. Please refresh the page.');
  console.error(e);
  return false;
});
initSettings();
initChips();
