# Search permalink audit handoff

The production parser change, workflow wiring and five regression tests from this
handoff were applied in commit `13954df7fb47143536b31ac447228aea86d81c43`. This
directory retains the original handoff documents and packet
manifest. The six additional standalone reproduction sources are in
[`tests/fixtures/permalink_audit_20261214`](../../../tests/fixtures/permalink_audit_20261214).
The original manifest refers to the complete external packet, including captured
logs and the redundant patch, which are not tracked in this checkout.

Exact original archive SHA-256:
`efd81217d9715ab313ab92abe6cb9d7d5dc3839e8d88d5b519a186281e90b201`.

From the repository root, run the retained source with the fix already applied:

```shell
node --test tests/test_permalink_newlines.mjs
python tests/fixtures/permalink_audit_20261214/matrix.py .
python scripts/validate.py
```

The optional browser probes need Playwright plus a Chromium executable. Use only
a trusted local checkout and synthetic inputs; capture logs outside the repo.
The supplied START-HERE and LIMITATIONS files describe the original audit
environment, not all later qualification of this feature branch.

## Independent Windows review

All 5,400 matrix cases, 24 Node tests, catalog validation and the offline
build passed. Native Chrome passed all 15 browser checks, including actual
back/forward, reload and CSV export. The browser replay used sandboxing and
registered .mjs as text/javascript in its temporary HTTP server; Windows had
defaulted to text/plain. The archived probe itself remains byte-for-byte intact.
