// The archive page (spec of 2026-12-17: the v1 knowledge graph as an archive
// page). The datahub serves index.html, unchanged, for every address that
// starts with /ark:. Its script reads the ARK from the address, fetches the one
// data file that holds it, and shows that ARK's triples in a table.
//
// The script keeps its working parts in `globalThis.archive`, and only touches
// the page when there is one, so these tests run it in Node without a browser.
//
// Run from the repository root: node --test v2/archive/*.test.mjs

import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const html = readFileSync(new URL('./index.html', import.meta.url), 'utf-8');
const script = html.match(/<script>([\s\S]*)<\/script>/)?.[1];
assert.ok(script, 'index.html carries its script inline');
const context = {};
vm.createContext(context);
vm.runInContext(script, context);
const archive = context.archive;

const TM01 = '352ac3d883a848206acd7a5dec9f5653';
const DATA = 'https://colonialcollections-nl-s3-001.p-322.com/v1/archive/';

test('the page is kept out of search engines', () => {
  assert.match(html, /<meta name="robots" content="noindex">/);
});

test('the ARK is read from the address, in both spellings', () => {
  for (const path of [`/ark:/27023/${TM01}`, `/ark:27023/${TM01}`]) {
    assert.deepEqual({...archive.parseArk(path)}, {naan: '27023', name: TM01});
  }
});

test('whatever follows the name is ignored', () => {
  assert.deepEqual({...archive.parseArk(`/ark:/27023/${TM01}/anything/else`)}, {
    naan: '27023',
    name: TM01,
  });
});

test('an address that is no ARK gives nothing', () => {
  assert.equal(archive.parseArk('/objects'), null);
  assert.equal(archive.parseArk('/ark:/27023/'), null);
});

test('an ARK of 27023 is looked up in the file named after its first three characters', () => {
  assert.equal(
    archive.fileFor({naan: '27023', name: TM01}),
    `${DATA}352.json`
  );
});

test('an ARK of another NAAN is not looked up', () => {
  assert.equal(archive.fileFor({naan: '48229', name: 'p322:blog:01HX'}), null);
});

const rows = [
  [
    'http://www.w3.org/1999/02/22-rdf-syntax-ns#type',
    'iri',
    'http://www.cidoc-crm.org/cidoc-crm/E22_Human-Made_Object',
    '',
  ],
  [
    'http://www.cidoc-crm.org/cidoc-crm/P1_is_identified_by',
    'iri',
    'https://n2t.net/ark:/27023/0a1b2c3d4e5f60718293a4b5c6d7e8f9',
    '',
  ],
  ['http://www.w3.org/2000/01/rdf-schema#label', 'literal', 'Hoed', 'nl'],
  ['http://www.w3.org/2000/01/rdf-schema#label', 'literal', 'Hat', 'en'],
  [
    'http://www.cidoc-crm.org/cidoc-crm/P3_has_note',
    'literal',
    '<script>alert(1)</script> & "x"',
    '',
  ],
];
const fetchOf = data => {
  const asked = [];
  const fetchJson = async url => {
    asked.push(url);
    return data;
  };
  return {asked, fetchJson};
};

test('an ARK in the archive shows its triples, with English column headings', async () => {
  const {asked, fetchJson} = fetchOf({[TM01]: rows});
  const out = await archive.render(`/ark:/27023/${TM01}`, fetchJson);

  assert.deepEqual(asked, [`${DATA}352.json`]);
  assert.match(out, /<th>Property<\/th>/);
  assert.match(out, /<th>Value<\/th>/);
  assert.doesNotMatch(out, /Eigenschap|Waarde/);
  assert.equal((out.match(/<tr>/g) ?? []).length, rows.length + 1);
});

test('the line above the table is in Dutch and in English', async () => {
  const {fetchJson} = fetchOf({[TM01]: rows});
  const out = await archive.render(`/ark:/27023/${TM01}`, fetchJson);

  assert.ok(
    out.includes(
      'Gearchiveerd record uit Koloniale Collecties versie 1, stand van 17 december 2026'
    )
  );
  assert.ok(
    out.includes(
      'Archived record from Colonial Collections version 1, as of 17 December 2026'
    )
  );
});

test('a value that is another ARK links to its own archive page', async () => {
  const {fetchJson} = fetchOf({[TM01]: rows});
  const out = await archive.render(`/ark:/27023/${TM01}`, fetchJson);

  assert.ok(out.includes('href="/ark:/27023/0a1b2c3d4e5f60718293a4b5c6d7e8f9"'));
});

test('any other address is a link out', async () => {
  const {fetchJson} = fetchOf({[TM01]: rows});
  const out = await archive.render(`/ark:/27023/${TM01}`, fetchJson);

  assert.ok(
    out.includes('href="http://www.cidoc-crm.org/cidoc-crm/E22_Human-Made_Object"')
  );
});

test('a text shows its language tag', async () => {
  const {fetchJson} = fetchOf({[TM01]: rows});
  const out = await archive.render(`/ark:/27023/${TM01}`, fetchJson);

  assert.match(out, /Hoed[^<]*<span class="lang">nl<\/span>/);
  assert.match(out, /Hat[^<]*<span class="lang">en<\/span>/);
});

test('text from the data is shown as text, never as HTML', async () => {
  const {fetchJson} = fetchOf({[TM01]: rows});
  const out = await archive.render(`/ark:/27023/${TM01}`, fetchJson);

  assert.doesNotMatch(out, /<script>/);
  assert.ok(out.includes('&lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;x&quot;'));
});

const notInArchive = out => {
  assert.ok(out.includes('Deze identifier staat niet in het archief'));
  assert.ok(out.includes('This identifier is not in the archive'));
  assert.doesNotMatch(out, /<table/);
};

test('an ARK that is not in its file is not in the archive', async () => {
  const {fetchJson} = fetchOf({[TM01]: rows});
  notInArchive(
    await archive.render('/ark:/27023/352fffffffffffffffffffffffffffff', fetchJson)
  );
});

test('an ARK whose file does not exist is not in the archive', async () => {
  const {fetchJson} = fetchOf(null);
  notInArchive(await archive.render(`/ark:/27023/${TM01}`, fetchJson));
});

test('an ARK of another NAAN is not in the archive, and nothing is fetched', async () => {
  const {asked, fetchJson} = fetchOf({});
  notInArchive(await archive.render('/ark:/48229/p322:blog:01HX', fetchJson));
  assert.deepEqual(asked, []);
});

// The v1 nanopublication vocabulary: 22 ARKs whose name carries a fragment,
// such as 9819f32405815dc7f2e0ecd9d8a9e604#Nanopub (measured in the split of
// 2026-12-18). A browser never sends the part after # to the server, so the
// page reads it from the address itself (owner, 2026-12-18).
const VOCAB = '9819f32405815dc7f2e0ecd9d8a9e604';
const TYPE_OF = 'http://www.w3.org/1999/02/22-rdf-syntax-ns#type';

test('a name with a fragment is looked up with its fragment', async () => {
  const {asked, fetchJson} = fetchOf({[`${VOCAB}#Nanopub`]: rows});
  const out = await archive.render(`/ark:/27023/${VOCAB}`, fetchJson, '#Nanopub');

  assert.deepEqual(asked, [`${DATA}981.json`]);
  assert.match(out, /<table/);
  assert.ok(out.includes(`ark:/27023/${VOCAB}#Nanopub`));
});

test('without a fragment the name alone is shown: the vocabulary itself', async () => {
  const {fetchJson} = fetchOf({[VOCAB]: rows.slice(0, 1), [`${VOCAB}#Nanopub`]: rows});
  const out = await archive.render(`/ark:/27023/${VOCAB}`, fetchJson, '');

  assert.equal((out.match(/<tr>/g) ?? []).length, 2);
  assert.ok(!out.includes('#Nanopub'));
});

test('a fragment the archive does not have falls back to the name alone', async () => {
  const {fetchJson} = fetchOf({[TM01]: rows});
  const out = await archive.render(`/ark:/27023/${TM01}`, fetchJson, '#top');

  assert.equal((out.match(/<tr>/g) ?? []).length, rows.length + 1);
});

test('a link to a vocabulary term keeps its fragment', async () => {
  const withTerm = [
    [TYPE_OF, 'iri', `https://n2t.net/ark:/27023/${VOCAB}#creator`, ''],
  ];
  const {fetchJson} = fetchOf({[TM01]: withTerm});
  const out = await archive.render(`/ark:/27023/${TM01}`, fetchJson);

  assert.ok(out.includes(`href="/ark:/27023/${VOCAB}#creator"`));
});
