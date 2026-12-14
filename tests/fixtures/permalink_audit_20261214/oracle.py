"""Independent catalog oracle (no imports from Atlas)."""
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit
from datetime import date

FIELDS = {'name': 8, 'subcategory': 5, 'id': 4, 'summary': 3, 'category': 2, 'kind': 1}


def words(value):
    # Scan Unicode categories explicitly instead of using the production regex.
    plain = ''.join(c for c in unicodedata.normalize('NFKD', value)
                    if not unicodedata.category(c).startswith('M')).lower()
    def word(c):
        return c == '_' or unicodedata.category(c)[0] in 'LN'
    out = []
    i = 0
    while i < len(plain):
        if plain[i] == 'c' and (i == 0 or not word(plain[i-1])):
            technical = next((t for t in ('c++', 'c#') if plain.startswith(t, i)), None)
            if technical:
                out.append(technical)
                i += len(technical)
                continue
        if not word(plain[i]):
            i += 1
            continue
        j = i + 1
        while j < len(plain) and word(plain[j]):
            j += 1
        out.append(plain[i:j])
        i = j
    return out


def expected(records, query='', category='', kind='', match='all'):
    terms = words(query)
    ranked = []
    for r in records:
        if category and category != r['category'] or kind and kind != r['kind']:
            continue
        fields = {k: words(r[k]) for k in FIELDS}
        scores = []
        for term in terms:
            score = 0
            for field, weight in FIELDS.items():
                tokens = fields[field]
                hit = (term in tokens if len(term) == 1 or term in ('c++', 'c#')
                       else term in ' '.join(tokens))
                if hit:
                    score = max(score, weight)
            scores.append(score)
        if scores and not (any(scores) if match == 'any' else all(scores)):
            continue
        ranked.append((-sum(scores), r['name'].lower(), r['id']))
    return [row[2] for row in sorted(ranked)]


def read_catalog(root):
    records = json.loads((Path(root) / 'data/resources.json').read_text(encoding='utf-8'))
    assert isinstance(records, list)
    ids = set()
    for entry in records:
        for key in (*FIELDS, 'url', 'verified_on'):
            assert isinstance(entry[key], str) and entry[key].strip(), (entry, key)
        ident = entry['id']
        assert re.fullmatch(r'[a-z][a-z0-9]*(?:-[a-z0-9]+)*', ident), ident
        assert ident not in ids, ident
        ids.add(ident)
        url = urlsplit(entry['url'])
        assert url.scheme == 'https' and url.hostname and not url.username and not url.password, ident
        assert date.fromisoformat(entry['verified_on']), ident
    return records
