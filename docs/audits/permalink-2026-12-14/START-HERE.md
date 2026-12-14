# Awesome Tech Atlas — permalink consistency audit

**Status:** reproducible defect fixed locally; candidate ready for independent review, not approved for release.  
**Repository:** https://github.com/sanskarIN/awesome-tech-atlas  
**Verified upstream main:** `1d645bf005730f6a6d6d6403a709fe504c00cc19` (read-only GitHub connector, commit lookup for `main`).  
**Audit date:** 2026-12-14 (UTC). See `evidence/provenance.log` for exact file hashes and toolchain.  
**Boundary:** isolated local workspace; no GitHub writes, deployment, dependency change, or catalog mutation.

## Finding

A valid URL-encoded line break in the search parameter changes the meaning of a query when the explorer restores it. For example, `?q=Rust%0APython&match=any` ought to match the two words separately. `parseFilters()` decodes the LF, and assigning the value to the HTML search input strips it. The app subsequently reads `RustPython`, producing zero results instead of six. With `kind=official-docs`, it returns zero instead of four. CR and CRLF are affected as well. This is not just a ranking difference; it can hide all expected resources.

The candidate replaces CRLF, CR, and LF with a single ASCII space **before** applying the existing 120-character cap in `site/search.mjs`. This is the shared canonical filter parser, not a generated artifact. Ordinary one-line queries and the existing category, kind, ranking, match-mode, and comparison-ID semantics remain unchanged for the exercised cases. The patch includes five regression tests and wires the test file into the existing validation workflow command. It changes three files: one production expression (two explanatory comment lines), one workflow command, and a 31-line test file. No entries or editorial descriptions were changed.

## Results

| Check | Baseline | Candidate |
|---|---:|---:|
| Independent filter/URL matrix (47 records, 19 categories, 8 kinds) | 5,318/5,400 | 5,400/5,400 |
| Node regression tests | 0/5 | 5/5 |
| Real Chromium input + search module | 5/10 | 10/10 |
| Actual explorer HTML/JS in Chromium with simulated URL/history adapter | 2/4 | 4/4 |
| One-filter control: programming languages | 9 results | 9 results |

Counts are per suite, not a sum of distinct tests. The matrix contains 15 queries × 20 category choices × 9 kind choices × 2 match modes. Its independent Python oracle validates required catalog fields, ID shape/uniqueness and HTTPS destinations, implements tokenization by scanning Unicode character categories, and independently computes ordered IDs. It is not the upstream validator. Actual DOM tests check card IDs, counts, clear controls, comparison state, diacritics, zero results, and same-label fixtures. The actual back/forward navigation attempt was blocked; only simulated `popstate` restoration passed.

Six affected existing entries were checked using first-party pages; all were readable with supporting content, and none was removed. See `SOURCE-AUDIT.md`. For the unfiltered `any` query the expected ordered IDs are `python`, `python-unittest`, `embedded-rust`, `rust`, `numpy`, `scikit-learn`; with `kind=official-docs` they are `python`, `python-unittest`, `numpy`, `scikit-learn`.

## Independent replay

Use a new local checkout of the verified upstream commit. Do not push or deploy. Extract this ZIP outside the checkout. In a shell with Git, Node 22, and Python 3 (and Playwright/Chromium already installed for browser checks), set `HANDOFF` to the absolute extracted directory and `REPO` to the absolute checkout directory. The browser probes accept `--chromium /path/to/chromium` if needed; otherwise use installed Playwright Chromium. All commands below are local.

```sh
cd "$HANDOFF"
sha256sum -c SHA256SUMS.txt
cd "$REPO"
git rev-parse HEAD
# Compare with the upstream SHA above; ensure a clean isolated working tree.
git status --short
# Expected baseline failure (exit 1) for each new regression suite:
python "$HANDOFF/tests/matrix.py" "$REPO"
python "$HANDOFF/tests/dom_permalink_probe.py" "$REPO"
python "$HANDOFF/tests/app_inmemory_probe.py" "$REPO"
# Apply only after examining the patch.
git apply --check "$HANDOFF/atlas-permalink.patch"
git apply "$HANDOFF/atlas-permalink.patch"
node --check site/search.mjs
node --check site/app.mjs
node --test tests/test_permalink_newlines.mjs
python "$HANDOFF/tests/matrix.py" "$REPO"
python "$HANDOFF/tests/dom_permalink_probe.py" "$REPO"
python "$HANDOFF/tests/app_inmemory_probe.py" "$REPO"
# Required follow-up checks with full checkout and a working local browser:
python scripts/validate.py
python scripts/build_offline.py --output /tmp/atlas-offline-review.html
node --test tests/test_search.mjs tests/test_cli_csv_parity.mjs tests/test_offline_script.mjs tests/test_app_fallback.mjs tests/test_permalink_newlines.mjs
python "$HANDOFF/tests/browser_permalink_audit.py" "$REPO"
```

Baseline Node evidence was collected by placing the new regression test in the isolated baseline snapshot and running it against the unmodified production parser. A duplicate editable test file is supplied in `tests/` for inspection; its identical new repository file is added by the patch. The patch was also applied in a separate baseline snapshot and syntax/Node checks passed (`evidence/patch-replay.log`). The source inputs were retrieved at pinned commit and verified against Git blob hashes; the full checkout is intentionally not bundled. Synthetic duplicate-label records are constructed in the tests, not included in the catalog. See `LIMITATIONS.md` before approving.
