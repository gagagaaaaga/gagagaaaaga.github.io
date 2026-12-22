// Quick retrieval check: asks sample questions and prints what the site would cite.
// Each test lists the provision a correct answer must cite in its top 3, and the second
// list checks which explainer is shown, including when the honest answer is "no match".
import { pipeline, env } from '@huggingface/transformers';
import { readFileSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { search, buildBM25, buildGuideBM25, guideMap } from '../js/retrieve.js';

const here = dirname(fileURLToPath(import.meta.url));
const data = (f) => join(here, '../data', f);
const meta = JSON.parse(readFileSync(data('index.json')));
if (existsSync(join(here, 'models', meta.model))) { env.localModelPath = join(here, 'models') + '/'; env.allowRemoteModels = false; }
const chunks = JSON.parse(readFileSync(data('chunks.json')));
const guide = JSON.parse(readFileSync(data('guide.json')));
const f32 = (f) => { const b = readFileSync(data(f)); return new Float32Array(b.buffer, b.byteOffset, b.length / 4); };
const store = { chunks, guide, vectors: f32('vectors.bin'), guideVectors: f32('guide_vectors.bin'), dim: meta.dim,
  guideRows: meta.guide_rows, bm25: buildBM25(chunks), guideBm25: buildGuideBM25(guide), gmap: guideMap(chunks, guide) };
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

// [question, explainer id or null for "no clear match", provision quoted first (optional)]
const answers = [
  // provisions asked for by name or number
  ['What does the 14th amendment say?', 'amend-14', 'amend-14-sec-1'],
  ['What is the 5th amendment?', 'amend-5', 'amend-5'],
  ['What is the fourth amendment?', 'amend-4', 'amend-4'],
  ['What does amendment XXI say?', 'amend-21', 'amend-21'],
  ['twenty-first amendment', 'amend-21', 'amend-21-sec-1'],
  ['What does amendment 23 say?', null, 'amend-23-sec-1'],
  ['What does the 14th amendment say about public debt?', 'amend-14', 'amend-14-sec-4'],
  ['What does article 2 section 4 say?', 'impeachment', 'art-2-sec-4'],
  ['What is Title VII?', 'cra-title-7', 'sec-703'],
  ['title III of the ADA', 'ada-title-3', 'sec-302'],
  ['What is the 28th amendment?', null],
  ['What is the thirty-first amendment?', null],
  // everyday questions that used to get the wrong explainer
  ['Can the president serve three terms?', 'amend-22', 'amend-22'],
  ['Who can vote?', 'who-can-vote'],
  ['Do I have to pay income tax?', 'amend-16', 'amend-16'],
  ['Can they deport me without a hearing?', 'amend-5', 'amend-5'],
  // topics these documents do not cover
  ['Do I have a right to an abortion?', 'gap-abortion'],
  ['Do I have a right to healthcare?', 'gap-healthcare'],
  ['Can my landlord evict me?', 'gap-housing'],
  ['Can I be jailed for debt?', 'gap-debt'],
  ['Can Facebook delete my posts?', 'gap-private'],
  ['Does the First Amendment apply to Facebook?', 'gap-private'],
  ['What is Title IX?', 'gap-title-ix'],
  ['Do I need ID to vote?', 'gap-voter-id'],
  // not about rights at all
  ['hello', null],
  ['How do I bake a chocolate cake?', null],
  ['What is the weather today?', null],
];
let right = 0;
for (const [q, want, first] of answers) {
  const t = await embed([meta.query_prefix + q], { pooling: meta.pooling, normalize: true });
  const r = search(t.data, q, store, { k: 6 });
  const top = r.results[0]?.chunk.provision_key || '';
  const ok = (r.guide?.id ?? null) === want && (!first || top === first || top.startsWith(first + '-'));
  right += ok ? 1 : 0;
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${q} -> ${r.guide?.id ?? 'no clear match'} (${r.confidence}), quotes ${top || 'nothing'}`);
}
console.log(`\n${right}/${answers.length} questions get the expected explainer`);

// Keyword-only mode (used until the model loads, or if it cannot).
const keyword = [['What is habeas corpus?', 'art-1-sec-9'], ['What does the 14th amendment say?', 'amend-14'], ['hello', null], ['best pizza near me', null]];
let kw = 0;
for (const [q, want] of keyword) {
  const r = search(null, q, store, { k: 6 });
  const ok = (r.guide?.id ?? null) === want && (want || r.confidence === 'none');
  kw += ok ? 1 : 0;
  console.log(`${ok ? 'PASS' : 'FAIL'}  keyword only: ${q} -> ${r.guide?.id ?? 'no clear match'}`);
}
console.log(`\n${kw}/${keyword.length} keyword-only questions behave`);
// Every note must point at something that exists.
const notes = JSON.parse(readFileSync(data('notes.json')));
const lost = Object.keys(notes).filter((k) => !chunks.some((c) => c.doc === k || `${c.doc}:${c.provision_key}` === k || `${c.doc}:${c.provision_key}`.startsWith(k + '-')));
if (lost.length) console.log('notes that match nothing:', lost.join(', '));
process.exitCode = pass === tests.length && right === answers.length && kw === keyword.length && !lost.length ? 0 : 1;
