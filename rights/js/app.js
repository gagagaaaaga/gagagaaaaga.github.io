// know.your.rights. — the website side of the RAG pipeline.
// 1. load the vector store (chunks.json + vectors.bin + guide)
// 2. turn the question into a vector with the same embedding model the index was built with
// 3. retrieve the closest passages (retrieve.js)
// 4. compose the answer: plain meaning + why it exists + quoted sources with page links
// 5. optional: send only those passages to Claude with the visitor's own API key
import { search, buildBM25, guideMap } from './retrieve.js';

const TRANSFORMERS = 'https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.8.1';
const ANTHROPIC_SDK = 'https://esm.sh/@anthropic-ai/sdk@0';
const KEY_STORE = 'kyr-anthropic-key';

const $ = (s) => document.querySelector(s);
const statusEl = $('#status');
const log = $('#log');
let store = null;
let meta = null;
let embedder = null;     // null until the model is ready
let embedFailed = false;
let sessionKey = localStorage.getItem(KEY_STORE) || '';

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

function setStatus(t) { statusEl.textContent = t; }

async function loadStore() {
  const get = (f) => fetch('data/' + f).then((r) => { if (!r.ok) throw new Error(f); return r; });
  const [m, chunks, guide, vec, gvec] = await Promise.all([
    get('index.json').then((r) => r.json()),
    get('chunks.json').then((r) => r.json()),
    get('guide.json').then((r) => r.json()),
    get('vectors.bin').then((r) => r.arrayBuffer()),
    get('guide_vectors.bin').then((r) => r.arrayBuffer()),
  ]);
  meta = m;
  store = {
    chunks, guide, dim: m.dim,
    vectors: new Float32Array(vec),
    guideVectors: new Float32Array(gvec),
    guideRows: m.guide_rows,
    bm25: buildBM25(chunks),
    gmap: guideMap(chunks, guide),
  };
  renderSources(chunks);
}

async function loadModel() {
  try {
    const { pipeline, env } = await import(TRANSFORMERS);
    env.allowLocalModels = false;
    embedder = await pipeline('feature-extraction', meta.model, { dtype: meta.dtype });
    setStatus(`Ready. Searching ${store.chunks.length} passages from ${new Set(store.chunks.map((c) => c.doc)).size} official documents.`);
  } catch (e) {
    embedFailed = true;
    console.warn('embedding model failed to load, using keyword search', e);
    setStatus('The meaning-based search model could not load, so answers use keyword search only.');
  }
}

async function embedQuestion(q) {
  if (!embedder) return null;
  const t = await embedder([meta.query_prefix + q], { pooling: meta.pooling, normalize: meta.normalize });
  return t.data;
}

function renderSources(chunks) {
  const docs = new Map();
  for (const c of chunks) {
    if (!docs.has(c.doc)) docs.set(c.doc, { title: c.doc_title, publisher: c.publisher, url: c.url.split('#')[0], n: 0 });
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
    p.textContent = ` ${d.publisher}. ${d.n} passages.`;
    li.append(a, p);
    ul.append(li);
  }
}

function pageText(c) {
  const pages = c.printed_pages;
  const isStat = pages[0].includes('Stat.');
  const label = isStat ? pages.join(', ') : (pages.length > 1 ? 'pages ' : 'page ') + pages.join('-');
  const pdf = c.url.endsWith('.pdf') || c.url.includes('.pdf#') ? ` (PDF page ${c.pdf_pages.join('-')})` : '';
  return label + pdf;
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
  li.append(head, quote, link);
  return li;
}

function renderAnswer(question, res) {
  const node = $('#answer-tpl').content.cloneNode(true);
  const art = node.querySelector('.answer');
  art.querySelector('.you').textContent = question;
  // Only show an explainer when the question clearly matches one (scores come from
  // testing everyday and off-topic questions; keyword-only mode has no score).
  const clearMatch = res.guideScore >= 0.66 || !embedder;
  const g = clearMatch ? res.guide : null;
  const top = res.results[0]?.chunk;
  art.querySelector('.a-title').textContent = g ? g.title : (top ? `${top.doc_short}, ${top.provision}` : 'No match found');
  art.querySelector('.a-plain').textContent = g ? g.plain : 'Here are the passages from the official documents that match your question most closely.';
  art.querySelector('.a-why').textContent = g ? g.why : 'This site does not have a plain-English explainer that fits this question. Read the quoted text and the official source below.';
  if (!g || (embedder && res.guideScore < 0.75)) {
    const warn = document.createElement('p');
    warn.className = 'muted small';
    warn.textContent = 'Heads up: this is the closest match in these documents, but your question may be about something they do not cover, such as a state or local law or a court decision. Check the quoted text, and ask a lawyer or legal aid office about your situation.';
    art.querySelector('.a-why').after(warn);
  }
  const main = art.querySelector('.cites:not(.more-cites)');
  const more = art.querySelector('.more-cites');
  res.results.forEach((r, i) => (i < 2 ? main : more).append(citeItem(r, i + 1)));
  if (res.results.length <= 2) art.querySelector('.more').remove();
  log.append(art);
  art.scrollIntoView({ behavior: 'smooth', block: 'start' });
  return art;
}

// ---------------------------------------------------------------- optional Claude answer
async function claudeAnswer(question, res, art) {
  if (!sessionKey) return;
  const box = art.querySelector('.ai');
  const out = art.querySelector('.ai-text');
  box.hidden = false;
  out.textContent = 'Writing an answer from these passages...';
  const sources = res.results.map((r, i) => {
    const c = r.chunk;
    return `[${i + 1}] ${c.doc_title} | ${c.provision} | ${pageText(c)} | ${c.url}\n${c.text}`;
  }).join('\n\n');
  const explainer = res.guide ? `Site explainer for the closest provision (background, not official text):\n${res.guide.title}\n${res.guide.plain}\n${res.guide.why}` : '';
  try {
    const { default: Anthropic } = await import(ANTHROPIC_SDK);
    const client = new Anthropic({ apiKey: sessionKey, dangerouslyAllowBrowser: true });
    const msg = await client.beta.messages.create({
      model: 'claude-opus-5-5',
      max_tokens: 2000,
      betas: ['server-side-fallback-2026-07-01'],
      fallbacks: 'default',
      output_config: { effort: 'low' },
      system: 'You answer questions about rights and laws in the United States for the know.your.rights. website. ' +
        'Use only the numbered source passages and the site explainer you are given. In plain language, explain (1) what the right or rule is, ' +
        '(2) why it exists, and (3) exactly where it comes from, citing passages like [1] with their document, article or section, and page. ' +
        'If the passages do not answer the question, say so plainly. Keep it under 200 words. You are not giving legal advice; ' +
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
  if (!question || !store) return;
  $('#q').value = '';
  setStatus('Searching...');
  const qv = await embedQuestion(question);
  const res = search(qv, question, store, { k: 6 });
  const art = renderAnswer(question, res);
  setStatus(embedder ? 'Ready.' : (embedFailed ? 'Keyword search only.' : 'Answered with keyword search while the meaning-based model finishes loading.'));
  claudeAnswer(question, res, art);
}

function initSettings() {
  const panel = $('#settings');
  const btn = $('#settings-btn');
  const keyIn = $('#api-key');
  const remember = $('#remember-key');
  const status = $('#key-status');
  remember.checked = !!localStorage.getItem(KEY_STORE);
  keyIn.value = sessionKey;
  status.textContent = sessionKey ? 'Claude answers are on.' : 'Claude answers are off.';
  btn.addEventListener('click', () => {
    panel.hidden = !panel.hidden;
    btn.setAttribute('aria-expanded', String(!panel.hidden));
  });
  $('#save-key').addEventListener('click', () => {
    sessionKey = keyIn.value.trim();
    if (remember.checked && sessionKey) localStorage.setItem(KEY_STORE, sessionKey);
    else localStorage.removeItem(KEY_STORE);
    status.textContent = sessionKey ? 'Saved. Claude answers are on.' : 'Claude answers are off.';
  });
  $('#clear-key').addEventListener('click', () => {
    sessionKey = ''; keyIn.value = ''; localStorage.removeItem(KEY_STORE);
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
initSettings();
initChips();
try {
  await loadStore();
  setStatus('Loading the meaning-based search model (about 34 MB, only the first time)... You can already ask: keyword search works now.');
  loadModel();
} catch (e) {
  setStatus('Could not load the search index. Please refresh the page.');
  console.error(e);
}
