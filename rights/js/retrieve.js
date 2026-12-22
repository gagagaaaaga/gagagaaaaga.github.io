// know.your.rights. retrieval: finds the passages that best answer a question.
// Pure functions, no browser APIs, so the same code runs on the site and in the
// Node test script (pipeline/eval.mjs).
//
// Score for each chunk = a blend of three signals:
//   1. semantic:  cosine similarity between the question vector and the chunk vector
//   2. guide:     similarity between the question and the plain-English guide entry
//                 that explains this chunk's provision (bridges everyday words and legal text)
//   3. keyword:   BM25, a classic word-overlap score, so exact terms like "habeas corpus" win

export const WEIGHTS = { semantic: 0.55, guide: 0.3, keyword: 0.15 };

const STOP = new Set(('a an and are as at be by can could do does for from has have how i if in into is it its ' +
  'me my of on or our shall should so that the their them they this to us was we what when where which who why ' +
  'will with without would you your am any been being did there these those than then about').split(' '));

export function tokenize(text) {
  return (text.toLowerCase().match(/[a-z0-9]+/g) || [])
    .filter((w) => !STOP.has(w) && w.length > 1)
    .map((w) => w.replace(/(ies)$/, 'y').replace(/([^s])s$/, '$1'));
}

export function buildBM25(chunks) {
  return indexTexts(chunks.map((c) => `${c.provision} ${c.text}`));
}

export function buildGuideBM25(guide) {
  return indexTexts(guide.map((g) => `${g.title} ${g.plain} ${g.questions.join(' ')}`));
}

function indexTexts(texts) {
  const docs = texts.map(tokenize);
  const df = new Map();
  docs.forEach((d) => new Set(d).forEach((w) => df.set(w, (df.get(w) || 0) + 1)));
  const avg = docs.reduce((a, d) => a + d.length, 0) / docs.length;
  const tf = docs.map((d) => {
    const m = new Map();
    d.forEach((w) => m.set(w, (m.get(w) || 0) + 1));
    return m;
  });
  return { docs, df, avg, tf, n: docs.length };
}

function bm25Scores(index, query, k1 = 1.4, b = 0.75) {
  const q = [...new Set(tokenize(query))];
  return index.tf.map((m, i) => {
    let s = 0;
    for (const w of q) {
      const f = m.get(w);
      if (!f) continue;
      const idf = Math.log(1 + (index.n - index.df.get(w) + 0.5) / (index.df.get(w) + 0.5));
      s += idf * (f * (k1 + 1)) / (f + k1 * (1 - b + b * index.docs[i].length / index.avg));
    }
    return s;
  });
}

export function dot(a, aOff, b, bOff, dim) {
  let s = 0;
  for (let k = 0; k < dim; k++) s += a[aOff + k] * b[bOff + k];
  return s;
}

// Questions often name a provision outright ("What does the 14th amendment say?",
// "What is Title VII?"). Similarity search is poor at numbers, so those are read directly.
const ORDINALS = ('first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth ' +
  'fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth twenty-first twenty-second twenty-third ' +
  'twenty-fourth twenty-fifth twenty-sixth twenty-seventh').split(' ');
const ROMAN = ('i ii iii iv v vi vii viii ix x xi xii xiii xiv xv xvi xvii xviii xix xx xxi xxii xxiii xxiv xxv xxvi xxvii').split(' ');

function toNumber(word) {
  const w = word.toLowerCase().replace(/\s+/g, '-');
  if (/^\d+/.test(w)) return parseInt(w, 10);
  return (ORDINALS.indexOf(w) + 1) || (ROMAN.indexOf(w) + 1);
}

// Words that only ask for a provision's text ("What does the 14th amendment say?"). With
// nothing else to go on, its sections are quoted in their own order, Section 1 first.
const ASKING = new Set(tokenize('amendment amendments article section title act say says mean means meaning explain ' +
  'tell read text constitution ada vra civil voting rights us united states american disabilities 1964 1965 1990 ' +
  ORDINALS.join(' ').replace(/-/g, ' ')));
const onlyAsks = (question) => tokenize(question).every((w) => ASKING.has(w) || toNumber(w) > 0);

/**
 * Returns { doc, test(provisionKey) } when the question names one provision, else null.
 * `missing` is set for an amendment that does not exist.
 */
export function namedProvision(question) {
  const q = question.toLowerCase().replace(/[\u2010-\u2015]/g, '-');
  const under = (key) => (k) => k === key || k.startsWith(key + '-');
  const missing = { doc: 'constitution', test: () => false, missing: true };
  if (/\b(?:thirt|fort|fift|sixt|sevent|eight|ninet)y[ -]\w+\s+amendment\b/.test(q)) return missing;
  const ord = '(\\d{1,2}(?:st|nd|rd|th)|twenty[ -](?:first|second|third|fourth|fifth|sixth|seventh)|' + ORDINALS.slice(0, 20).join('|') + ')';
  let m = q.match(new RegExp('\\b' + ord + '\\s+amendment\\b')) || q.match(/\bamendment\s+(\d{1,2}|[ivx]+)\b(?!')/);
  if (m) {
    const n = toNumber(m[1]);
    return n >= 1 && n <= 27 ? { doc: 'constitution', test: under(`amend-${n}`) } : missing;
  }
  m = q.match(/\barticle\s+(\d|[iv]+)\b(?:[\s,]+section\s+(\d{1,2}))?/);
  if (m) {
    const n = toNumber(m[1]);
    return n >= 1 && n <= 7 ? { doc: 'constitution', test: under(`art-${n}` + (m[2] ? `-sec-${m[2]}` : '')) } : null;
  }
  const doc = /\bada\b|disabilit/.test(q) ? 'ada-1990'
    : /voting rights act|\bvra\b/.test(q) ? 'voting-rights-act-1965'
      : /civil rights act/.test(q) ? 'civil-rights-act-1964' : null;
  m = q.match(/\bsection\s+(\d{1,4})\b/);
  if (m && doc) return { doc, test: under(`sec-${m[1]}`) };
  m = q.match(/\btitle\s+(\d{1,2}|[ivx]+)\b/);
  if (m && doc !== 'voting-rights-act-1965') {
    const n = toNumber(m[1]);
    // Without the Act's name only Titles VI and VII are unmistakable: "Title II" could be
    // either Act, and "Title IX" usually means a 1972 education law.
    if (!doc && n !== 6 && n !== 7) return null;
    // Section 703 belongs to Title VII, 1001 to Title X, and so on.
    if (n >= 1 && n <= (doc === 'ada-1990' ? 5 : 11)) {
      return { doc: doc || 'civil-rights-act-1964', test: (k) => new RegExp(`^sec-${n}\\d\\d$`).test(k) };
    }
  }
  return null;
}

// Which guide entries explain a chunk? A guide key "amend-14-sec-1" covers chunks whose
// provision_key is exactly that or starts with it ("amend-4" covers "amend-4").
export function guideMap(chunks, guide) {
  return chunks.map((c) => guide
    .map((g, gi) => (g.doc === c.doc && g.keys.some((k) => c.provision_key === k || c.provision_key.startsWith(k + '-')) ? gi : -1))
    .filter((gi) => gi >= 0));
}

// Scores come from asking everyday and off-topic questions (see pipeline/eval.mjs):
// below WEAK the question is not about any explainer, at STRONG or above it clearly is.
export const WEAK = 0.66;
export const STRONG = 0.75;
// Same idea for word overlap, used only when the embedding model is not available.
const WEAK_KEYWORD = 4;

// Rescale scores to 0..1 across the candidates so the three signals can be blended.
function minmax(arr) {
  let lo = Infinity, hi = -Infinity;
  for (const v of arr) { if (v < lo) lo = v; if (v > hi) hi = v; }
  const span = hi - lo || 1;
  return arr.map((v) => (v - lo) / span);
}

/**
 * @param {Float32Array|null} qv  question vector (normalized), or null for keyword-only search
 * @param {string} question      raw question text (for keywords)
 * @param {object} store         { chunks, vectors, guide, guideVectors, guideRows, dim, bm25, guideBm25, gmap }
 * @param {object} opts          { k: number of chunks to return }
 * @returns {{results, guide, guideScore, confidence}} confidence is 'clear', 'maybe' or 'none';
 *   `missing` is true when the question names an amendment that does not exist
 */
export function search(qv, question, store, opts = {}) {
  const { chunks, vectors, guide, guideVectors, dim, bm25, guideBm25, gmap } = store;
  const k = opts.k || 6;
  const sem = chunks.map((_, i) => (qv ? dot(qv, 0, vectors, i * dim, dim) : 0));
  // guide similarity = best match among the entry's own vectors (meaning + sample questions),
  // or word overlap with the explainer when the embedding model is not available
  const gsim = qv ? guide.map(() => -1) : bm25Scores(guideBm25, question);
  if (qv) store.guideRows.forEach((gi, row) => { gsim[gi] = Math.max(gsim[gi], dot(qv, 0, guideVectors, row * dim, dim)); });
  const kw = bm25Scores(bm25, question);
  const semN = minmax(sem), kwN = minmax(kw), gN = minmax(gsim);
  const topG = Math.max(...gsim);
  const useGuide = topG >= (qv ? WEAK : WEAK_KEYWORD);
  const best = gsim.indexOf(topG);
  // "Does the First Amendment apply to Facebook?" names a provision but is really about the gap.
  const isGap = useGuide && guide[best].kind === 'gap' && (!qv || topG >= STRONG);
  const named = isGap ? null : namedProvision(question);
  const isNamed = (c) => named !== null && c.doc === named.doc && c.kind !== 'note' && named.test(c.provision_key);
  const inOrder = named !== null && onlyAsks(question);
  const w = qv ? WEIGHTS : { semantic: 0, guide: 0.5, keyword: 0.5 };
  const scored = chunks.map((c, i) => {
    const g = useGuide && gmap[i].length ? Math.max(...gmap[i].map((gi) => gN[gi])) : 0;
    // editor's notes are useful context but should not outrank the law itself
    const notePenalty = c.kind === 'note' ? 0.9 : 1;
    return {
      i,
      score: (isNamed(c) ? 10 + (inOrder ? (chunks.length - i) : 0) : 0) + notePenalty * (w.semantic * semN[i] + w.guide * g + w.keyword * kwN[i]),
      semantic: sem[i],
      keyword: kw[i],
      guide: g,
    };
  }).filter((s) => s.score > 0).sort((a, b) => b.score - a.score);

  // Keep the answer focused: at most 2 chunks per provision, at most k overall.
  const per = new Map();
  const results = [];
  for (const s of scored) {
    const c = chunks[s.i];
    const key = c.doc + ':' + c.provision_key;
    if ((per.get(key) || 0) >= 2) continue;
    per.set(key, (per.get(key) || 0) + 1);
    results.push({ ...s, chunk: c });
    if (results.length >= k) break;
  }

  // The provision was asked for by name: explain that one, or just quote it.
  if (results.length && isNamed(results[0].chunk)) {
    const about = guide.map((g, gi) => gi).filter((gi) => guide[gi].kind !== 'gap' &&
      chunks.some((c, i) => isNamed(c) && gmap[i].includes(gi)));
    // The explainer about just this provision beats one that covers several.
    about.sort((a, b) => guide[a].keys.length - guide[b].keys.length || gsim[b] - gsim[a]);
    // Asked for a whole Title, lead with its main rule rather than its definitions.
    const main = inOrder && about.length ? guide[about[0]].main : null;
    const at = main ? results.findIndex((r) => isNamed(r.chunk) && r.chunk.provision_key === main) : -1;
    if (at > 0) results.unshift(...results.splice(at, 1));
    return { results, guide: about.length ? guide[about[0]] : null, guideScore: 1, confidence: 'clear', named: true };
  }

  if (named?.missing) return { results: [], guide: null, guideScore: 0, confidence: 'none', missing: true };
  if (!useGuide) return { results, guide: null, guideScore: Math.max(0, topG), confidence: 'none' };

  // Make sure the provision the explainer talks about is quoted first, so the card
  // and its citation always agree.
  const covered = scored.find((s) => gmap[s.i].includes(best));
  if (covered) {
    const at = results.findIndex((r) => r.i === covered.i);
    if (at > 0) results.splice(at, 1);
    if (at !== 0) results.unshift({ ...covered, chunk: chunks[covered.i] });
    if (results.length > k) results.pop();
  }
  return { results, guide: guide[best], guideScore: topG, confidence: qv && topG >= STRONG ? 'clear' : 'maybe' };
}
