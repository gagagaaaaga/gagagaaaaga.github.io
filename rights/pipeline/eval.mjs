// Quick retrieval check: asks sample questions and prints what the site would cite.
// Each test lists the provision(s) a correct answer must cite in its top 3.
import { pipeline, env } from '@huggingface/transformers';
import { readFileSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { search, buildBM25, guideMap } from '../js/retrieve.js';

const here = dirname(fileURLToPath(import.meta.url));
const data = (f) => join(here, '../data', f);
const meta = JSON.parse(readFileSync(data('index.json')));
if (existsSync(join(here, 'models', meta.model))) { env.localModelPath = join(here, 'models') + '/'; env.allowRemoteModels = false; }
const chunks = JSON.parse(readFileSync(data('chunks.json')));
const guide = JSON.parse(readFileSync(data('guide.json')));
const f32 = (f) => { const b = readFileSync(data(f)); return new Float32Array(b.buffer, b.byteOffset, b.length / 4); };
const store = { chunks, guide, vectors: f32('vectors.bin'), guideVectors: f32('guide_vectors.bin'), dim: meta.dim,
  guideRows: meta.guide_rows, bm25: buildBM25(chunks), gmap: guideMap(chunks, guide) };
const embed = await pipeline('feature-extraction', meta.model, { dtype: meta.dtype });

const tests = [
  ['Can the police search my car without a warrant?', 'amend-4'],
  ['Do I have freedom of speech?', 'amend-1'],
  ['Can I own a gun?', 'amend-2'],
  ['Do I have to talk to the police?', 'amend-5'],
  ['Can my employer fire me because of my religion?', 'sec-703'],
  ['Can women vote?', 'amend-19'],
  ['Can a restaurant refuse to serve me because of my race?', 'sec-201'],
  ['What rights do people with disabilities have at work?', 'sec-102'],
  ['Why do we have rights at all?', 'rights'],
  ['Is slavery legal?', 'amend-13'],
  ['Do I have the right to a lawyer?', 'amend-6'],
  ['Can soldiers live in my house?', 'amend-3'],
  ['Can I be held in jail without being charged?', 'art-1-sec-9'],
  ['What age can I vote?', 'amend-26'],
  ['Can they make me pass a literacy test to vote?', 'sec-4'],
  ['Does a store have to be wheelchair accessible?', 'sec-302'],
  ['Can a state treat me unequally?', 'amend-14'],
  ['Do I need to pay a tax to vote?', 'amend-24'],
  ['Is cruel punishment allowed?', 'amend-8'],
  ['Do I need to be Christian to run for office?', 'art-6'],
];
let pass = 0;
for (const [q, want] of tests) {
  const t = await embed([meta.query_prefix + q], { pooling: meta.pooling, normalize: true });
  const r = search(t.data, q, store, { k: 6 });
  const top = r.results.slice(0, 3).map((x) => x.chunk.provision_key);
  const ok = top.some((k) => k === want || k.startsWith(want + '-'));
  pass += ok;
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${q}\n      guide: ${r.guide?.title}\n      ${r.results.slice(0, 3).map((x) => `${x.chunk.doc_short} | ${x.chunk.provision} (p. ${x.chunk.printed_pages.join(', ')})`).join('\n      ')}`);
}
console.log(`\n${pass}/${tests.length} questions cite the expected provision in the top 3`);
