#!/usr/bin/env python3
"""Cross-check all category/kind pairs, two search modes, and representative queries."""
import argparse
import itertools
import json
import subprocess
from pathlib import Path
from oracle import expected, read_catalog
p=argparse.ArgumentParser();p.add_argument('root',type=Path);a=p.parse_args()
records=read_catalog(a.root)
queries=['','rust','PYTHON','RÚST PÝTHON','Rust Python','Rust\nPython','Rust\rPython','Rust\r\nPython',
         'C','C++','C#','cpp-msvc','Python\ndocumentation','machine learning','zzzxnotfound']
categories=['']+sorted({r['category'] for r in records})
kinds=['']+sorted({r['kind'] for r in records})
cases=[dict(query=q,category=c,kind=k,match=m,ids=expected(records,q,c,k,m))
       for q,c,k,m in itertools.product(queries,categories,kinds,['all','any'])]
print(f'Independent matrix: {len(records)} records, {len(categories)-1} categories, {len(kinds)-1} kinds; {len(cases)} cases',flush=True)
res=subprocess.run(['node',str(Path(__file__).with_name('matrix.mjs')),str(a.root)],input=json.dumps(dict(records=records,cases=cases)),text=True)
raise SystemExit(res.returncode)
