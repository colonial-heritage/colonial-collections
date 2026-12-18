// The archive page (specs of 2026-12-17 and 2026-12-18: the v1 knowledge graph
// as an archive page, in the datahub's look, laid out like Triply's browser).
// The datahub serves index.html, unchanged, for every address that starts with
// /ark:. Its script reads the ARK from the address, fetches the one data file
// that holds it, and shows the record: the entity on the left (its code, its
// type, its address and the data provider's PID), its properties on the right,
// each with its values as chips carrying their label.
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
const ARK = 'https://n2t.net/ark:/27023/';
const CRM = 'http://www.cidoc-crm.org/cidoc-crm/';
const TYPE = 'http://www.w3.org/1999/02/22-rdf-syntax-ns#type';
const MEMBER_OF = 'https://linked.art/ns/terms/member_of';
const TITLE = '274fdd14f5ff9bf93b16faff91fcf923';
const NUMBER = '1f2419dabf5e511babaf913446053554';
const IMAGE = '2b7f9b30d94217be19b6317494756fea';
const HATS = 'https://hdl.handle.net/20.500.11840/termmaster10069430';
const COLLECTION = 'https://data.colonialcollections.nl/nmvw/collection-archives';
const HANDLE = 'https://hdl.handle.net/20.500.11840/1';

// TM-0-1 as it is in the archive, a little shortened, with its rows in the
// order of the data.
const rows = [
  [MEMBER_OF, 'iri', COLLECTION, ''],
  [CRM + 'P65_shows_visual_item', 'iri', ARK + IMAGE, ''],
  [CRM + 'P1_is_identified_by', 'iri', ARK + NUMBER, ''],
  [CRM + 'P1_is_identified_by', 'iri', ARK + TITLE, ''],
  [CRM + 'P2_has_type', 'iri', HATS, ''],
  [TYPE, 'iri', CRM + 'E22_Human-Made_Object', ''],
  [CRM + 'P3_has_note', 'literal', 'Hoed', 'nl'],
  [CRM + 'P3_has_note', 'literal', '<script>alert(1)</script> & "x"', ''],
];
const labels = {
  [ARK + NUMBER]: 'Identification number',
  [ARK + TITLE]: 'Title',
  [HATS]: 'hoeden / hats',
  [COLLECTION]: 'NMVW Collection Archives',
};

// One ARK in a data file: the data provider's PID (or null), whether the ARK
// is itself an object (true) or part of one (false), its triples, and the
// labels of the addresses among its values.
const entry = (r = rows, pid = null, object = true, l = labels) => ({pid, object, rows: r, labels: l});

const fetchOf = data => {
  const asked = [];
  const fetchJson = async url => {
    asked.push(url);
    return data;
  };
  return {asked, fetchJson};
};
const show = async (data, path = `/ark:/27023/${TM01}`, hash = '') =>
  archive.render(path, fetchOf(data).fetchJson, hash);

// The panels, cut out of the page's HTML.
const left = out => out.match(/<div class="entity">([\s\S]*?)<\/div>\s*<div class="properties">/)?.[1] ?? '';
const right = out => out.match(/<div class="properties">([\s\S]*)/)?.[1] ?? '';
const headings = out => [...right(out).matchAll(/<h2>([^<]*)<\/h2>/g)].map(m => m[1]);

// ---- the address and the data file ------------------------------------------

test('the page is kept out of search engines', () => {
  assert.match(html, /<meta name="robots" content="noindex">/);
});

test('the ARK is read from the address, in both spellings', () => {
  for (const path of [`/ark:/27023/${TM01}`, `/ark:27023/${TM01}`]) {
    assert.deepEqual({...archive.parseArk(path)}, {naan: '27023', name: TM01});
  }
});

test('whatever follows the name is ignored', () => {
  assert.deepEqual({...archive.parseArk(`/ark:/27023/${TM01}/anything/else`)}, {naan: '27023', name: TM01});
});

test('an address that is no ARK gives nothing', () => {
  assert.equal(archive.parseArk('/objects'), null);
  assert.equal(archive.parseArk('/ark:/27023/'), null);
});

test('an ARK of 27023 is looked up in the file named after its first three characters', () => {
  assert.equal(archive.fileFor({naan: '27023', name: TM01}), `${DATA}352.json`);
});

test('an ARK of another NAAN is not looked up', () => {
  assert.equal(archive.fileFor({naan: '48229', name: 'p322:blog:01HX'}), null);
});

// ---- the left panel: the entity -------------------------------------------------

test('the heading is the ARK code, as on Triply', async () => {
  assert.match(left(await show({[TM01]: entry()})), new RegExp(`<h1>${TM01}</h1>`));
});

test('the type is a chip in capitals under the heading', async () => {
  assert.match(left(await show({[TM01]: entry()})), /<span class="type">E22_HUMAN-MADE_OBJECT<\/span>/);
});

test('the full n2t address is shown, as a link', async () => {
  assert.ok(left(await show({[TM01]: entry()})).includes(`<a href="${ARK}${TM01}">${ARK}${TM01}</a>`));
});

test('an object shows the PID of its data provider in the left panel', async () => {
  const out = left(await show({[TM01]: entry(rows, HANDLE, true)}));

  assert.ok(out.includes('Persistente identifier van de bronhouder'));
  assert.ok(out.includes('Persistent identifier of the data provider'));
  assert.ok(out.includes(`<a href="${HANDLE}">${HANDLE}</a>`));
  assert.doesNotMatch(out, /object waartoe|object this record belongs to/);
});

test('a part shows the PID of the object it belongs to', async () => {
  const out = left(await show({[TM01]: entry(rows, HANDLE, false)}));

  assert.ok(out.includes('Persistente identifier van de bronhouder van het object waartoe dit record behoort'));
  assert.ok(out.includes('Persistent identifier of the data provider of the object this record belongs to'));
  assert.ok(out.includes(`<a href="${HANDLE}">${HANDLE}</a>`));
});

test('without a PID there is no PID block', async () => {
  const out = await show({[TM01]: entry(rows, null)});

  assert.doesNotMatch(out, /Persistente identifier van de bronhouder|Persistent identifier of the data provider/);
});

// ---- the right panel: the properties ----------------------------------------------

test('one block per property, named by its short name, in the order of the full address, as on Triply', async () => {
  assert.deepEqual(headings(await show({[TM01]: entry()})), [
    'P1_is_identified_by',
    'P2_has_type',
    'P3_has_note',
    'P65_shows_visual_item',
    'Type',
    'Member_of',
  ]);
});

test('several values of one property are chips under one heading', async () => {
  const out = right(await show({[TM01]: entry()}));
  const block = out.match(/<h2>P1_is_identified_by<\/h2>([\s\S]*?)<\/div>/)[1];

  assert.equal((block.match(/class="chip"/g) ?? []).length, 2);
});

test('a value that is another ARK is a chip with its label, linking to its own archive page', async () => {
  assert.ok(right(await show({[TM01]: entry()})).includes(`<a class="chip" href="/ark:/27023/${TITLE}">Title</a>`));
});

test('any other address is a chip with its label, linking out', async () => {
  const out = right(await show({[TM01]: entry()}));

  assert.ok(out.includes(`<a class="chip" href="${HATS}">hoeden / hats</a>`));
  assert.ok(out.includes(`<a class="chip" href="${COLLECTION}">NMVW Collection Archives</a>`));
});

test('an address without a label shows its code: the ARK name, or the last part of the address', async () => {
  const out = right(await show({[TM01]: entry()}));

  assert.ok(out.includes(`<a class="chip" href="/ark:/27023/${IMAGE}">${IMAGE}</a>`));
  assert.ok(out.includes(`<a class="chip" href="${CRM}E22_Human-Made_Object">E22_Human-Made_Object</a>`));
});

test('a text is a chip with its language tag', async () => {
  assert.match(right(await show({[TM01]: entry()})), /<span class="chip">Hoed <span class="lang">nl<\/span><\/span>/);
});

test('text from the data is shown as text, never as HTML', async () => {
  const out = await show({[TM01]: entry()});

  assert.doesNotMatch(out, /<script>/);
  assert.ok(out.includes('&lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;x&quot;'));
});

// ---- the notice and the contact line ----------------------------------------------

const NOTICE_EN =
  'This record dates back to the first version of the knowledge graph colonial collections. It is outdated and will not be maintained. As a service provider the datahub no longer coins its own persistent identifiers - you should update your records to use the persistent identifier of the data provider.';
const NOTICE_NL =
  'Dit record is afkomstig uit de eerste versie van de kennisgraaf van de Colonial Collections Datahub. Het is verouderd en wordt niet langer bijgehouden. Als dienstplatform geeft de datahub geen eigen persistente identifiers meer uit: werk uw gegevens bij met de persistente identifier van de bronhouder.';
const CONTACT_NL =
  'Neem voor meer informatie contact op met de desk van het Colonial Collections Consortium via &lt;CAMIEL EMAIL&gt;.';
const CONTACT_EN =
  'Contact the Colonial Collections Consortium desk at &lt;CAMIEL EMAIL&gt; for more information.';

test('the notice is above the panels, in Dutch and in English', async () => {
  const out = await show({[TM01]: entry()});

  assert.ok(out.includes(NOTICE_NL));
  assert.ok(out.includes(NOTICE_EN));
  assert.ok(out.indexOf(NOTICE_EN) < out.indexOf('<div class="entity">'));
  assert.doesNotMatch(out, /Gearchiveerd record|Archived record|<table/);
});

test('the contact line is on a record, in Dutch and in English', async () => {
  const out = await show({[TM01]: entry()});

  assert.ok(out.includes(CONTACT_NL));
  assert.ok(out.includes(CONTACT_EN));
});

// ---- not in the archive -------------------------------------------------------------

const notInArchive = out => {
  assert.ok(out.includes('Deze identifier staat niet in het archief'));
  assert.ok(out.includes('This identifier is not in the archive'));
  assert.ok(out.includes(CONTACT_NL));
  assert.ok(out.includes(CONTACT_EN));
  assert.doesNotMatch(out, /class="entity"/);
};

test('an ARK that is not in its file is not in the archive', async () => {
  notInArchive(await show({[TM01]: entry()}, '/ark:/27023/352fffffffffffffffffffffffffffff'));
});

test('an ARK whose file does not exist is not in the archive', async () => {
  notInArchive(await show(null));
});

test('an ARK of another NAAN is not in the archive, and nothing is fetched', async () => {
  const {asked, fetchJson} = fetchOf({});
  notInArchive(await archive.render('/ark:/48229/p322:blog:01HX', fetchJson));
  assert.deepEqual(asked, []);
});

// ---- the v1 nanopublication vocabulary ---------------------------------------------
// 22 ARKs whose name carries a fragment, such as
// 9819f32405815dc7f2e0ecd9d8a9e604#Nanopub (measured in the split of
// 2026-12-18). A browser never sends the part after # to the server, so the
// page reads it from the address itself (owner, 2026-12-18).

const VOCAB = '9819f32405815dc7f2e0ecd9d8a9e604';
const one = [[TYPE, 'iri', 'http://www.w3.org/2000/01/rdf-schema#Class', '']];

test('a name with a fragment is looked up with its fragment', async () => {
  const {asked, fetchJson} = fetchOf({[`${VOCAB}#Nanopub`]: entry(one)});
  const out = await archive.render(`/ark:/27023/${VOCAB}`, fetchJson, '#Nanopub');

  assert.deepEqual(asked, [`${DATA}981.json`]);
  assert.ok(out.includes(`<h1>${VOCAB}#Nanopub</h1>`));
});

test('without a fragment the name alone is shown: the vocabulary itself', async () => {
  const out = await show({[VOCAB]: entry(one), [`${VOCAB}#Nanopub`]: entry(rows)}, `/ark:/27023/${VOCAB}`, '');

  assert.ok(out.includes(`<h1>${VOCAB}</h1>`));
});

test('a fragment the archive does not have falls back to the name alone', async () => {
  assert.ok((await show({[TM01]: entry()}, `/ark:/27023/${TM01}`, '#top')).includes(`<h1>${TM01}</h1>`));
});

test('a link to a vocabulary term keeps its fragment', async () => {
  const out = await show({[TM01]: entry([[TYPE, 'iri', `${ARK}${VOCAB}#creator`, '']], null, true, {})});

  assert.ok(out.includes(`href="/ark:/27023/${VOCAB}#creator"`));
});

// ---- the datahub's look ------------------------------------------------------------

test('the page has the datahub header, with the logo linking to the datahub', () => {
  assert.match(
    html,
    /<header[\s\S]*<a href="https:\/\/v2\.colonialcollections\.nl\/"[\s\S]*<img [^>]*alt="Colonial Collections Datahub"[^>]*src="data:image\/png;base64,/
  );
});

test('the page has the datahub footer, with the consortium sentence in both languages', () => {
  assert.match(html, /<footer[\s\S]*De Colonial Collections DataHub is een project van het Colonial Collections Consortium\./);
  assert.match(html, /<footer[\s\S]*The Colonial Collections DataHub is a project of the Colonial Collections Consortium\./);
});

test('the page uses the colours of the datahub', () => {
  for (const colour of ['#082154', '#22609D']) {
    assert.ok(html.includes(colour), colour);
  }
});

// ---- the sunset line (owner, 2026-12-18) ---------------------------------------------

const SUNSET_NL = "Deze archiefpagina's blijven beschikbaar tot 1 januari 2029.";
const SUNSET_EN = 'These archive pages will remain available until 1 January 2029.';
const sunset = out => {
  assert.ok(out.includes(SUNSET_NL.replace("'", '&#39;')) || out.includes(SUNSET_NL));
  assert.ok(out.includes(SUNSET_EN));
};

test('a record carries the sunset line, in Dutch and in English', async () => {
  sunset(await show({[TM01]: entry()}));
});

test('the "not in the archive" page carries the sunset line too', async () => {
  sunset(await show({}));
});

// ---- data.colonialcollections.nl: the v1 datasets (owner, 2026-12-18) --------------
// The same page serves the old dataset addresses of Triply's platform. Only the
// five public main datasets are listed, each with its description, its number
// of triples, CC0 (owner: every dataset of the datahub is CC0) and its HDT file
// in the public bucket. An old dataset address, also with whatever Triply put
// after it, shows that one dataset; anything else on the name shows the list.

const DATA_HOST = 'data.colonialcollections.nl';
const HDT = 'https://colonialcollections-nl-s3-001.p-322.com/v1/hdt/';
const datasets = [
  ['data-hub/knowledge-graph', 'Knowledge Graph', '38,193,245'],
  ['data-hub/search-graph', 'Search Graph', '7,341,419'],
  ['nmvw/collection-archives', 'NMVW Collection Archives', '48,190,188'],
  ['nmvw/thesaurus', 'Thesaurus', '216,103'],
  ['Bronbeek/collections', 'Collections', '13,122,846'],
];
const onData = (path, fetchJson = fetchOf({}).fetchJson) => archive.render(path, fetchJson, '', DATA_HOST);
const names = out => [...out.matchAll(/<h2 class="dataset">([^<]*)<\/h2>/g)].map(m => m[1]);

test('the home page lists the five datasets, in this order', async () => {
  assert.deepEqual(names(await onData('/')), datasets.map(d => d[1]));
});

test('each dataset shows its triples, CC0 and its HDT file', async () => {
  const out = await onData('/');
  for (const [path, , triples] of datasets) {
    assert.ok(out.includes(`<a href="${HDT}${path}.hdt">`), path);
    assert.ok(out.includes(triples), triples);
  }
  assert.equal((out.match(/CC0 1\.0/g) ?? []).length, 5);
});

test('an old dataset address shows that one dataset', async () => {
  assert.deepEqual(names(await onData('/nmvw/collection-archives')), ['NMVW Collection Archives']);
  assert.deepEqual(names(await onData('/Bronbeek/collections')), ['Collections']);
});

test("whatever Triply put after a dataset's address shows that dataset", async () => {
  assert.deepEqual(names(await onData('/data-hub/knowledge-graph/table')), ['Knowledge Graph']);
  assert.deepEqual(names(await onData('/data-hub/knowledge-graph/graphs?x=1')), ['Knowledge Graph']);
});

test('any other address on the name shows the list', async () => {
  assert.equal(names(await onData('/rijksmuseum')).length, 5);
  assert.equal(names(await onData('/sarah/pm-sampo')).length, 5);
});

test('nothing is fetched for the dataset pages', async () => {
  const {asked, fetchJson} = fetchOf({});
  await onData('/', fetchJson);
  assert.deepEqual(asked, []);
});

test('the dataset pages carry the notice, the sunset line and the contact line', async () => {
  const out = await onData('/');
  assert.ok(out.includes(NOTICE_NL) && out.includes(NOTICE_EN));
  sunset(out);
  assert.ok(out.includes(CONTACT_NL) && out.includes(CONTACT_EN));
});

test('an ARK on the dataset name is still shown as an ARK', async () => {
  const {fetchJson} = fetchOf({[TM01]: entry()});
  const out = await archive.render(`/ark:/27023/${TM01}`, fetchJson, '', DATA_HOST);
  assert.ok(out.includes(`<h1>${TM01}</h1>`));
});

// ---- api.colonialcollections.nl: the same downloads page (owner, 2026-12-18) -------
// Triply's API addresses start with /datasets/<account>/<dataset>/…; those
// show that one dataset, anything else the list.

const API_HOST = 'api.colonialcollections.nl';
const onApi = path => archive.render(path, fetchOf({}).fetchJson, '', API_HOST);

test('the api name shows the five datasets', async () => {
  assert.deepEqual(names(await onApi('/')), datasets.map(d => d[1]));
});

test("an old SPARQL address on the api name shows that dataset", async () => {
  assert.deepEqual(names(await onApi('/datasets/data-hub/knowledge-graph/services/kg/sparql')), ['Knowledge Graph']);
});

test('an old dataset address on the api name shows that dataset', async () => {
  assert.deepEqual(names(await onApi('/datasets/nmvw/collection-archives')), ['NMVW Collection Archives']);
});

test('any other address on the api name shows the list', async () => {
  assert.equal(names(await onApi('/accounts?limit=500')).length, 5);
});

test('the api name carries the notice, the sunset line and the contact line', async () => {
  const out = await onApi('/');
  assert.ok(out.includes(NOTICE_EN));
  sunset(out);
  assert.ok(out.includes(CONTACT_EN));
});

test('an ARK on the api name is still shown as an ARK', async () => {
  const {fetchJson} = fetchOf({[TM01]: entry()});
  const out = await archive.render(`/ark:/27023/${TM01}`, fetchJson, '', API_HOST);
  assert.ok(out.includes(`<h1>${TM01}</h1>`));
});

test('the settings name both data and api as archive hosts', () => {
  const settings = JSON.parse(readFileSync(new URL('../settings.json', import.meta.url), 'utf-8'));
  assert.deepEqual(settings.archiveHosts, ['data.colonialcollections.nl', 'api.colonialcollections.nl']);
});
