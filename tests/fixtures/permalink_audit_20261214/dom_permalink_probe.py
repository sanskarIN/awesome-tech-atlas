#!/usr/bin/env python3
"""Real Chromium DOM probe, no network navigation. Uses exact search source."""
import argparse
import json
import re
from pathlib import Path
from playwright.sync_api import sync_playwright
from oracle import read_catalog, expected

p = argparse.ArgumentParser()
p.add_argument('root', type=Path)
p.add_argument('--chromium')
a = p.parse_args()
records = read_catalog(a.root)
module = (a.root / 'site/search.mjs').read_text(encoding='utf-8')
cases = [
 ('one-filter', '', 'programming-languages', '', 'all'),
 ('normal any', 'Rust Python', '', '', 'any'),
 ('diacritics and combined filters', 'RÚST PÝTHON', 'programming-languages', 'official-docs', 'any'),
 ('LF', 'Rust\nPython', '', '', 'any'),
 ('CR and combined filters', 'Rust\rPython', 'programming-languages', 'official-docs', 'any'),
 ('CRLF and kind', 'Rust\r\nPython', '', 'official-docs', 'any'),
 ('AND LF', 'Python\ndocumentation', 'programming-languages', 'official-docs', 'all'),
 ('technical token LF', 'C++\nRust', 'programming-languages', '', 'any'),
 ('zero', 'zzzxnotfound', 'programming-languages', 'official-docs', 'all'),
 ('empty any', '', '', 'official-guide', 'any'),
]
from urllib.parse import urlencode
fails = 0
with sync_playwright() as pl:
    b = pl.chromium.launch(executable_path=a.chromium, headless=True, args=['--no-sandbox'])
    print('Chromium', b.version)
    page = b.new_page()
    page.set_content('<input type="search" id="query" maxlength="120">')
    for label, q, category, kind, match in cases:
        params = '?' + urlencode(dict(q=q, category=category, kind=kind, match=match))
        result = page.evaluate('''async ({module, records, params}) => {
          const source = URL.createObjectURL(new Blob([module], {type:'text/javascript'}));
          try {
            const api = await import(source);
            const filters = api.parseFilters(params);
            // Mirrors app.mjs restoreFromUrl and currentFilters, using actual browser input.
            const input = document.querySelector('#query');
            input.value = filters.query;
            const restored = {...filters, query: input.value.slice(0,120)};
            return {query:input.value, ids:api.searchResources(records,restored).map(r=>r.id),
                    selected:api.parseComparison(params,records), serialized:api.filtersToQuery(restored)};
          } finally { URL.revokeObjectURL(source); }
        }''', dict(module=module, records=records, params=params))
        want = expected(records,q,category,kind,match)
        canonical_query = re.sub(r'\r\n?|\n', ' ', q)
        ok = result['ids'] == want and result['query'] == canonical_query
        fails += not ok
        print(json.dumps(dict(case=label, passed=ok, expected=want, expected_query=canonical_query, **result), ensure_ascii=False))
    b.close()
print(f'{len(cases)-fails}/{len(cases)} passed')
raise SystemExit(bool(fails))
