#!/usr/bin/env python3
"""Execute actual app and HTML in Chromium; simulated URL/history, no HTTP navigation."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlencode, urlsplit, parse_qs
from playwright.sync_api import sync_playwright, expect
from oracle import read_catalog, expected

p = argparse.ArgumentParser(); p.add_argument('root',type=Path); p.add_argument('--chromium'); a=p.parse_args()
root=a.root
records=read_catalog(root)
html=(root/'site/index.html').read_text(encoding='utf-8')
html=html.replace('<script type="module" src="./app.mjs"></script>','').replace('<link rel="stylesheet" href="./styles.css">','')
search=(root/'site/search.mjs').read_text(encoding='utf-8')
app=(root/'site/app.mjs').read_text(encoding='utf-8')
# Remove only the known module import, just as the offline generator bundles source.
end=app.index('} from "./search.mjs";')+len('} from "./search.mjs";')
assert app.startswith('import {')
source='const window = globalThis.__atlasTestWindow;\n'+search+'\n'+app[end:]

def query(**kwargs): return '?'+urlencode(kwargs)

with sync_playwright() as pl:
    browser=pl.chromium.launch(executable_path=a.chromium,headless=True,args=['--no-sandbox'])
    print('Chromium',browser.version,'; actual HTML and app DOM; URL/history adapter simulated')
    def create(catalog,initial):
        page=browser.new_page(accept_downloads=True)
        page.set_content(html)
        page.evaluate('''async ({catalog,initial,source}) => {
          globalThis.__ATLAS_EMBEDDED_CATALOG__ = catalog;
          const location = {protocol:'https:',pathname:'/site/',search:initial,hash:''};
          globalThis.__atlasTestWindow = {
            location,
            history:{replaceState(_state,_title,next){location.search=new URL(next,'https://fixture.invalid').search;}},
            addEventListener:(...args)=>globalThis.addEventListener(...args),
          };
          globalThis.__restore = (search) => {location.search=search; globalThis.dispatchEvent(new PopStateEvent('popstate'));};
          const url=URL.createObjectURL(new Blob([source],{type:'text/javascript'}));
          try {await import(url);} finally {URL.revokeObjectURL(url);}
        }''',dict(catalog=catalog,initial=initial,source=source))
        expect(page.locator('#query')).to_be_enabled()
        return page
    def verify(page, catalog, q='',category='',kind='',match='all'):
        want=expected(catalog,q,category,kind,match)
        ids=page.locator('#cards [data-compare-id]').evaluate_all('(nodes)=>nodes.map(n=>n.dataset.compareId)')
        assert ids==want, (ids,want,page.locator('#query').input_value())
        assert page.locator('#results-status').inner_text()==f'Showing {len(want)} of {len(catalog)} curated resources.'
        assert page.locator('#empty').is_visible()==(not want)
        assert page.locator('#export-results').is_enabled()==bool(want)
        return want
    checks=[]
    page=create(records,query(q='Rust\nPython',match='any',kind='official-docs',compare='rust,python,rust,unknown'))
    def check(name,fn):
        try: print('PASS',name,fn()); checks.append((name,True))
        except Exception as e: print('FAIL',name,repr(e)); checks.append((name,False))
    check('initial permalink actual app',lambda:verify(page,records,'Rust\nPython',kind='official-docs',match='any'))
    def select():
        assert page.locator('#compare-status').inner_text()=='2 of 3 resources selected for comparison.'
        assert page.locator('.comparison-name').all_text_contents()==[next(r['name'] for r in records if r['id']==i) for i in ('rust','python')]
        page.locator('#query').fill('RÚST PÝTHON')
        page.locator('#category').select_option('programming-languages')
        assert verify(page,records,'RÚST PÝTHON','programming-languages','official-docs','any')==['python']
        assert page.locator('[data-compare-id="python"]').get_attribute('aria-pressed')=='true'
        saved=page.evaluate('globalThis.__atlasTestWindow.location.search')
        assert parse_qs(saved[1:])['compare']==['rust,python']
        page.locator('#query').fill('zzzxnotfound')
        verify(page,records,'zzzxnotfound','programming-languages','official-docs','any')
        page.locator('#clear-filters').click()
        verify(page,records)
        assert page.locator('#match-mode').input_value()=='all'
        assert page.locator('#compare-status').inner_text()=='2 of 3 resources selected for comparison.'
        assert parse_qs(page.evaluate('globalThis.__atlasTestWindow.location.search')[1:])=={'compare':['rust,python']}
        page.locator('#clear-comparison').click()
        assert page.locator('#compare-status').inner_text()=='0 of 3 resources selected for comparison.'
        return 'comparison IDs, clear/reset, diacritics, zero results'
    check('real form controls and clearing',select)
    def restore():
        one=query(q='Rust\nPython',match='any',kind='official-docs')
        two=query(category='programming-languages',kind='official-guide')
        page.evaluate('s=>globalThis.__restore(s)',two)
        verify(page,records,category='programming-languages',kind='official-guide')
        page.evaluate('s=>globalThis.__restore(s)',one)
        problem=None
        try: verify(page,records,'Rust\nPython',kind='official-docs',match='any')
        except AssertionError as e: problem=str(e)
        page.evaluate('s=>globalThis.__restore(s)',two)
        verify(page,records,category='programming-languages',kind='official-guide')
        assert problem is None,problem
        return 'simulated popstate dispatch, not actual history navigation'
    check('popstate restoration',restore)
    page.close()
    synthetic=[dict(records[0],id='fixture-a',name='Café guide',subcategory='Shared label',category='programming-languages'),dict(records[0],id='fixture-b',name='Café guide',subcategory='Shared label',category='web-development')]
    page=create(synthetic,query(q='CAFE',category='web-development',kind='official-docs',compare='fixture-a,fixture-b'))
    def repeated():
        assert verify(page,synthetic,'CAFE','web-development','official-docs')==['fixture-b']
        assert page.locator('#compare-status').inner_text()=='2 of 3 resources selected for comparison.'
        assert page.locator('[data-compare-id="fixture-b"]').get_attribute('aria-pressed')=='true'
        return 'synthetic only'
    check('repeated labels across categories',repeated)
    browser.close()
print(json.dumps({'pass':sum(v for _,v in checks),'total':len(checks),'results':checks}))
raise SystemExit(not all(v for _,v in checks))
