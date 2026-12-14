import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { parseFilters, searchResources, filtersToQuery, parseComparison } from '../site/search.mjs';
const records = JSON.parse(readFileSync(new URL('../data/resources.json', import.meta.url), 'utf8'));
for (const separator of ['\n','\r','\r\n']) {
  test(`permalink preserves search input boundaries ${JSON.stringify(separator)}`, () => {
    const params = new URLSearchParams({q:`Rust${separator}Python`,match:'any',kind:'official-docs',compare:'rust,python'});
    const filters = parseFilters(params.toString());
    assert.equal(filters.query,'Rust Python');
    const actual = searchResources(records, filters).map(r=>r.id);
    const expected = searchResources(records,{query:'Rust Python',matchMode:'any',kind:'official-docs'}).map(r=>r.id);
    assert.deepEqual(actual,expected);
    assert.ok(actual.includes('python'));
    const restored = filtersToQuery(filters,parseComparison(params.toString(),records));
    assert.deepEqual(parseFilters(restored),filters);
    assert.deepEqual(parseComparison(restored,records),['rust','python']);
  });
}
test('all-word search and ordinary query control', () => {
  const filters = parseFilters('?q=Python%0Adocumentation&category=programming-languages&kind=official-docs');
  assert.equal(filters.query,'Python documentation');
  assert.deepEqual(searchResources(records,filters).map(r=>r.id),['python']);
  assert.deepEqual(parseFilters('?q=C%2B%2B+Rust&match=any'), {query:'C++ Rust',category:'',kind:'',matchMode:'any'});
});
test('query limit is enforced after replacing CRLF', () => {
  const query = 'x'.repeat(118)+'\r\nY';
  const parsed = parseFilters(new URLSearchParams({q:query}).toString());
  assert.equal(parsed.query,'x'.repeat(118)+' Y');
  assert.equal(parsed.query.length,120);
});
