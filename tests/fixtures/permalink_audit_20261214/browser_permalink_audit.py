#!/usr/bin/env python3
"""Exercise the real Atlas page against canonical data; no writes to the repo."""
import argparse
import csv
import functools
import io
import json
import mimetypes
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlencode, urlparse, parse_qs
from playwright.sync_api import sync_playwright, expect
from oracle import read_catalog, expected


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('--chromium', help='Optional installed Chromium executable')
    parser.add_argument('--intercept', action='store_true', help='Serve exact local bytes through Playwright routing instead of HTTP transport')
    args = parser.parse_args()
    root = args.root.resolve()
    records = read_catalog(root)
    by_id = {r['id']: r for r in records}
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(root))
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = 'https://atlas.test/site/' if args.intercept else f'http://127.0.0.1:{server.server_port}/site/'
    passed, failed = [], []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=args.chromium, headless=True,
                                        args=['--no-sandbox'])
            print('Chromium:', browser.version, flush=True)
            page = browser.new_page(accept_downloads=True)
            if args.intercept:
                print('Transport: virtual origin; exact local file bytes, no external network')
                def local_route(route):
                    path = urlparse(route.request.url).path
                    path = path + 'index.html' if path.endswith('/') else path
                    candidate = (root / path.lstrip('/')).resolve()
                    if not candidate.is_relative_to(root) or not candidate.is_file():
                        return route.fulfill(status=404, body='Missing local input')
                    mime = 'text/javascript' if candidate.suffix == '.mjs' else mimetypes.guess_type(candidate.name)[0]
                    route.fulfill(status=200, content_type=mime or 'application/octet-stream', body=candidate.read_bytes())
                page.route('https://atlas.test/**', local_route)
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            if not (root / 'site/styles.css').is_file():
                print('NOTE: missing stylesheet stubbed; functional DOM only, no layout claims')
                page.route('**/styles.css', lambda r: r.fulfill(status=200, content_type='text/css', body=''))

            def go(**params):
                page.goto(url + ('?' + urlencode(params) if params else ''))
                expect(page.locator('#query')).to_be_enabled()

            def verify(q='', category='', kind='', match='all', source=None):
                source = records if source is None else source
                lookup = {r['id']: r for r in source}
                want = expected(source, q, category, kind, match)
                actual = page.locator('#cards [data-compare-id]').evaluate_all(
                    '(nodes) => nodes.map(x => x.dataset.compareId)')
                status = page.locator('#results-status').inner_text()
                assert actual == want, f'expected={want} actual={actual} status={status!r} input={page.locator("#query").input_value()!r}'
                assert status == f'Showing {len(want)} of {len(source)} curated resources.'
                assert page.locator('#empty').is_visible() == (not want)
                assert page.locator('#export-results').is_enabled() == bool(want)
                for card, ident in zip(page.locator('#cards article').all(), want, strict=True):
                    assert card.locator('.card-title').inner_text() == lookup[ident]['name']
                    assert card.locator('.official-link').get_attribute('href') == lookup[ident]['url']
                return want

            def run(name, fn):
                try:
                    detail = fn()
                    passed.append(name)
                    print('PASS', name, detail if detail is not None else '', flush=True)
                except Exception as e:
                    failed.append(name)
                    print('FAIL', name, repr(e), flush=True)

            def direct(q, category='', kind='', match='all'):
                go(q=q, category=category, kind=kind, match=match)
                return verify(q, category, kind, match)

            # Same oracle across both baseline and fixed runs; failures do not skip controls.
            run('one-filter control', lambda: (go(category='programming-languages'), verify(category='programming-languages'))[1])
            run('ordinary any-word', lambda: direct('Rust Python', match='any'))
            run('case and diacritics + category + kind', lambda: direct('RÚST PÝTHON', 'programming-languages', 'official-docs', 'any'))
            run('LF permalink + any', lambda: direct('Rust\nPython', match='any'))
            run('CR permalink + category + kind', lambda: direct('Rust\rPython', 'programming-languages', 'official-docs', 'any'))
            run('CRLF permalink + kind', lambda: direct('Rust\r\nPython', kind='official-docs', match='any'))
            run('LF permalink + all words', lambda: direct('Python\ndocumentation', 'programming-languages', 'official-docs', 'all'))
            run('technical token + linebreak', lambda: direct('C++\nRust', 'programming-languages', match='any'))
            run('empty query and any mode', lambda: direct('', kind='official-guide', match='any'))
            run('true zero results', lambda: direct('zzzxnotfound', 'programming-languages', 'official-docs'))

            def compare_clear():
                go(q='Rust Python', match='any', category='programming-languages', compare='rust,python,rust,unknown')
                want = verify('Rust Python', 'programming-languages', match='any')
                assert page.locator('#compare-status').inner_text() == '2 of 3 resources selected for comparison.'
                assert page.locator('.comparison-name').all_text_contents() == [by_id['rust']['name'], by_id['python']['name']]
                page.locator('#clear-filters').click()
                verify()
                assert page.locator('#match-mode').input_value() == 'all'
                assert page.locator('#query').input_value() == ''
                assert parse_qs(urlparse(page.url).query) == {'compare': ['rust,python']}
                page.locator('#clear-comparison').click()
                assert page.locator('#compare-status').inner_text() == '0 of 3 resources selected for comparison.'
                assert not urlparse(page.url).query
                return want
            run('clear filters preserves stable shortlist; clear comparison removes it', compare_clear)

            def export_reload():
                go(q='Rust Python', match='any', kind='official-docs')
                want = verify('Rust Python', kind='official-docs', match='any')
                page.locator('#query').fill('RÚST PÝTHON')
                verify('RÚST PÝTHON', kind='official-docs', match='any')
                saved = page.url
                page.reload()
                expect(page.locator('#query')).to_be_enabled()
                assert page.url == saved
                verify('RÚST PÝTHON', kind='official-docs', match='any')
                with page.expect_download() as d:
                    page.locator('#export-results').click()
                rows = list(csv.DictReader(io.StringIO(Path(d.value.path()).read_text(encoding='utf-8-sig'))))
                assert [r['id'] for r in rows] == want
                return want
            run('generated permalink reload and CSV order', export_reload)

            def history():
                go(q='Rust\nPython', match='any', kind='official-docs')
                first = page.url
                go(category='programming-languages', kind='official-guide')
                second = page.url
                verify(category='programming-languages', kind='official-guide')
                page.go_back()
                expect(page.locator('#query')).to_be_enabled()
                assert page.url == first
                # Always execute forward even if baseline back state is wrong.
                problem = None
                try:
                    verify('Rust\nPython', kind='official-docs', match='any')
                except AssertionError as exc:
                    problem = str(exc)
                page.go_forward()
                expect(page.locator('#query')).to_be_enabled()
                assert page.url == second
                verify(category='programming-languages', kind='official-guide')
                assert problem is None, problem
            run('back/forward between two navigated permalinks', history)

            def repeated_labels():
                # Test-only records with same name and subcategory; never alter canonical JSON.
                synthetic = [dict(records[0], id='fixture-a', name='Café guide', subcategory='Shared label', category='programming-languages'),
                             dict(records[0], id='fixture-b', name='Café guide', subcategory='Shared label', category='web-development')]
                page.route('**/data/resources.json', lambda r: r.fulfill(json=synthetic))
                try:
                    go(q='CAFE', category='web-development', kind='official-docs', compare='fixture-a,fixture-b')
                    want = verify('CAFE', 'web-development', 'official-docs', source=synthetic)
                    assert want == ['fixture-b']
                    assert page.locator('#compare-status').inner_text() == '2 of 3 resources selected for comparison.'
                    assert page.locator('#cards [data-compare-id="fixture-b"]').get_attribute('aria-pressed') == 'true'
                    return want
                finally:
                    page.unroute('**/data/resources.json')
            run('repeated labels across categories (synthetic fixture)', repeated_labels)
            run('no JavaScript exceptions', lambda: (_ for _ in ()).throw(AssertionError(errors)) if errors else None)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
    print(json.dumps({'passed': passed, 'failed': failed, 'total': len(passed)+len(failed)}, ensure_ascii=False))
    return int(bool(failed))


if __name__ == '__main__':
    raise SystemExit(main())
