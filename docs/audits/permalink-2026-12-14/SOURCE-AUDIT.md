# Editorial and destination review

Audit date: 2026-12-14 UTC; web retrieval around 07:16–07:17 UTC (session clock, not HTTP server timestamps). All six IDs are from the pinned canonical catalog and were suppressed by the baseline `Rust%0APython` any-word query. The returned source pages were readable and identified the expected documentation. Raw status, response headers and redirect hop history were not exposed by the retrieval interface, so the result below is content-level availability, not an HTTP 200 certification. No observed transient page failures; no visible destination change. No link removals, description edits or date updates.

| Existing stable ID | Canonical first-party destination | Catalog verified date | Source content and editorial assessment |
|---|---|---|---|
| `python` | https://docs.python.org/3/ | 2026-11-08 | Official documentation index includes introductory material, language syntax/reference and library module reference. Supports the recorded scope. |
| `rust` | https://doc.rust-lang.org/book/ | 2026-11-08 | Official book identifies language learning material. The [ownership chapter](https://doc.rust-lang.org/book/ch04-00-understanding-ownership.html), [type chapter](https://doc.rust-lang.org/book/ch03-02-data-types.html), and [error-handling chapter](https://doc.rust-lang.org/book/ch09-00-error-handling.html) substantiate ownership, borrowing, data types and error-handling coverage. Scope is consistent; no need to change the entry. |
| `scikit-learn` | https://scikit-learn.org/stable/ | 2026-11-08 | Project index covers predictive models, feature processing, parameter selection and evaluation. Supports the catalog's estimator, preprocessing, model-selection and evaluation scope. |
| `embedded-rust` | https://docs.rust-embedded.org/book/ | 2026-11-08 | Book introduction identifies bare-metal systems and microcontrollers as its focus; the [maintainer repository](https://github.com/rust-embedded/book) identifies firmware documentation. Supports recorded scope and community provenance. |
| `numpy` | https://numpy.org/doc/stable/ | 2026-11-08 | Project documentation describes multidimensional array objects, numerical routines and API reference. Supports recorded scope. |
| `python-unittest` | https://docs.python.org/3/library/unittest.html | 2026-11-24 | Standard-library reference covers cases, assertions, setup/teardown, suites, discovery and runners. Supports recorded scope. |

Decision: retain all six canonical destinations; no editorial discrepancy requiring a change was identified from these pages. The Rust book links to a stable HTML path, but a link appearing on a page is not evidence of an HTTP redirect. Leave the canonical URL intact. No source summary has been copied into the catalog.
