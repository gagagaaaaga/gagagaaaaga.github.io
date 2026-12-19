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
  const docs = chunks.map((c) => tokenize(`${c.provision} ${c.text}`));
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

// Which guide entries explain a chunk? A guide key "amend-14-sec-1" covers chunks whose
// provision_key is exactly that or starts with it ("amend-4" covers "amend-4").
export function guideMap(chunks, guide) {
  return chunks.map((c) => guide
    .map((g, gi) => (g.doc === c.doc && g.keys.some((k) => c.provision_key === k || c.provision_key.startsWith(k + '-')) ? gi : -1))
    .filter((gi) => gi >= 0));
}

// Rescale scores to 0..1 across the candidates so the three signals can be blended.
function minmax(arr) {
  let lo = Infinity, hi = -Infinity;
  for (const v of arr) { if (v < lo) lo = v; if (v > hi) hi = v; }
  const span = hi - lo || 1;
  return arr.map((v) => (v - lo) / span);
}

/**
 * @param {Float32Array} qv      question vector (normalized)
 * @param {string} question      raw question text (for keywords)
 * @param {object} store         { chunks, vectors, guide, guideVectors, guideRows, dim, bm25, gmap }
 * @param {object} opts          { k: number of chunks to return, semanticOnly }
 */
export function search(qv, question, store, opts = {}) {
  const { chunks, vectors, guide, guideVectors, dim, bm25, gmap } = store;
  const k = opts.k || 6;
  const sem = chunks.map((_, i) => (qv ? dot(qv, 0, vectors, i * dim, dim) : 0));
  // guide similarity = best match among the entry's own vectors (meaning + sample questions)
  const gsim = guide.map(() => (qv ? -1 : 0));
  if (qv) store.guideRows.forEach((gi, row) => { gsim[gi] = Math.max(gsim[gi], dot(qv, 0, guideVectors, row * dim, dim)); });
  const kw = bm25Scores(bm25, question);
  const semN = minmax(sem), kwN = minmax(kw), gN = minmax(gsim);
  const scored = chunks.map((c, i) => {
    const g = gmap[i].length ? Math.max(...gmap[i].map((gi) => gN[gi])) : 0;
    const w = qv ? WEIGHTS : { semantic: 0, guide: 0, keyword: 1 };
    // editor's notes are useful context but should not outrank the law itself
    const notePenalty = c.kind === 'note' ? 0.9 : 1;
    return {
      i,
      score: notePenalty * (w.semantic * semN[i] + w.guide * g + w.keyword * kwN[i]),
      semantic: sem[i],
      keyword: kw[i],
      guide: g,
    };
  }).sort((a, b) => b.score - a.score);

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

  // The explainer card: the best guide entry that covers one of the top 3 results,
  // otherwise the best guide entry overall when it is a strong match on its own.
  let best = null;
  for (const r of results.slice(0, 3)) {
    for (const gi of gmap[r.i]) if (!best || gsim[gi] > gsim[best]) best = gi;
  }
  const topGuide = gsim.indexOf(Math.max(...gsim));
  if (best === null || (gsim[topGuide] - gsim[best] > 0.06)) best = topGuide;
  if (!qv) {
    best = results.length && gmap[results[0].i].length ? gmap[results[0].i][0] : null;
    return { results, guide: best === null ? null : guide[best], guideScore: 0 };
  }
  // Make sure the provision the explainer talks about is quoted first, so the card
  // and its citation always agree.
  const covered = scored.find((s) => gmap[s.i].includes(best));
  if (covered) {
    const at = results.findIndex((r) => r.i === covered.i);
    if (at !== 0) {
      if (at > 0) results.splice(at, 1);
      results.unshift({ ...covered, chunk: chunks[covered.i] });
      if (results.length > k) results.pop();
    }
  }
  return { results, guide: guide[best], guideScore: gsim[best] };
}
