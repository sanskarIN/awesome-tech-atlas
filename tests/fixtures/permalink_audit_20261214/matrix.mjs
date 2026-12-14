// Consume independently generated oracle cases from stdin; emit actual failures only.
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';
const root = resolve(process.argv[2]);
const api = await import(pathToFileURL(resolve(root, 'site/search.mjs')));
const { records, cases } = JSON.parse(readFileSync(0, 'utf8'));
let pass = 0, fail = 0;
for (const c of cases) {
  try {
    const params = new URLSearchParams({q:c.query, category:c.category,kind:c.kind,match:c.match});
    const restored = api.parseFilters(params.toString());
    // The independent oracle computes the raw semantic query; model only the browser's CR/LF stripping.
    const inputValue = restored.query.replace(/[\r\n]/g, '');
    const actual = api.searchResources(records, {...restored, query:inputValue}).map(r=>r.id);
    assert.deepEqual(actual,c.ids);
    const roundtrip = api.parseFilters(api.filtersToQuery({...restored,query:inputValue},['python','rust']));
    assert.deepEqual(api.searchResources(records, roundtrip).map(r=>r.id),c.ids);
    assert.deepEqual(api.parseComparison(api.filtersToQuery(restored,['python','rust','python','unknown']), records),['python','rust']);
    pass++;
  } catch (e) {
    if (fail < 12) console.log('FAIL',JSON.stringify(c), e.message);
    fail++;
  }
}
console.log(JSON.stringify({cases:cases.length,pass,fail}));
process.exitCode = fail ? 1 : 0;
