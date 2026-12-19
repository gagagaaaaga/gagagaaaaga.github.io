// Step 2 of the know.your.rights. pipeline: embeddings + vector store.
//
// Reads ../data/chunks.json, turns every chunk into a 384-number vector with the
// open BAAI bge-small-en-v1.5 model (the same model, same settings, that the
// website runs in your browser for your question), and writes the vector store:
//   ../data/vectors.bin   Float32 matrix, one row of 384 numbers per chunk
//   ../data/index.json    model name, dimensions, chunk count, build date
//
// Model files are read from ./models/ if present (handy offline), otherwise
// downloaded from Hugging Face.
import { pipeline, env } from '@huggingface/transformers';
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const here = dirname(fileURLToPath(import.meta.url));
const MODEL = 'Xenova/bge-small-en-v1.5';
if (existsSync(join(here, 'models', MODEL))) {
  env.localModelPath = join(here, 'models') + '/';
  env.allowRemoteModels = false;
}

const chunks = JSON.parse(readFileSync(join(here, '../data/chunks.json'), 'utf8'));
const embed = await pipeline('feature-extraction', MODEL, { dtype: 'q8' });

// What gets embedded: the provision's name and document title give each chunk
// context ("Amendment IV ... U.S. Constitution") on top of its own words.
const passage = (c) => `${c.doc_short}. ${c.provision}. ${c.text}`;

const DIM = 384;
const out = new Float32Array(chunks.length * DIM);
const BATCH = 16;
for (let i = 0; i < chunks.length; i += BATCH) {
  const batch = chunks.slice(i, i + BATCH).map(passage);
  const t = await embed(batch, { pooling: 'cls', normalize: true });
  out.set(t.data, i * DIM);
  process.stderr.write(`\rembedded ${Math.min(i + BATCH, chunks.length)}/${chunks.length}`);
}
process.stderr.write('\n');

writeFileSync(join(here, '../data/vectors.bin'), Buffer.from(out.buffer));

// The plain-English guide entries are embedded too. A question in everyday words
// ("Do I have to talk to the police?") often matches the guide's wording better
// than 18th-century legal text, and each guide entry points at the provisions it explains.
const guide = JSON.parse(readFileSync(join(here, '../data/guide.json'), 'utf8'));
// One vector for the entry's title + plain meaning, and one for each sample question,
// so a question phrased like one of them matches that entry strongly.
const gtexts = [], guideRows = [];
guide.forEach((g, gi) => {
  for (const t of [`${g.title}. ${g.plain}`, ...g.questions]) { gtexts.push(t); guideRows.push(gi); }
});
const gout = new Float32Array(gtexts.length * DIM);
for (let i = 0; i < gtexts.length; i += BATCH) {
  const t = await embed(gtexts.slice(i, i + BATCH), { pooling: 'cls', normalize: true });
  gout.set(t.data, i * DIM);
}
writeFileSync(join(here, '../data/guide_vectors.bin'), Buffer.from(gout.buffer));
writeFileSync(join(here, '../data/index.json'), JSON.stringify({
  model: MODEL,
  dtype: 'q8',
  pooling: 'cls',
  normalize: true,
  query_prefix: 'Represent this sentence for searching relevant passages: ',
  dim: DIM,
  count: chunks.length,
  guide_count: guide.length,
  guide_rows: guideRows,
  built: new Date().toISOString().slice(0, 10),
}, null, 2));
console.log(`wrote ${chunks.length} chunk vectors and ${guide.length} guide vectors x ${DIM} dims`);
