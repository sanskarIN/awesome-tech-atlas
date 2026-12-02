import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { resourcesToCsv, searchResources } from "../site/search.mjs";

const ROOT = resolve(fileURLToPath(new URL("..", import.meta.url)));
const base = {
  category: "programming-languages",
  subcategory: "Reference materials",
  kind: "official-docs",
  url: "https://example.org/",
  verified_on: "2026-11-08",
};
const records = [
  { ...base, id: "alpha", name: "Alpha", summary: "A useful guide for learning" },
  {
    ...base, id: "beta", name: "Beta",
    subcategory: 'A "quoted", field',
    summary: "\t+SUM(1,2)", url: "https://example.org/beta",
  },
  {
    ...base, id: "gamma", name: "Gamma",
    summary: "A guide with Café and emoji 🚀", url: "https://example.org/gamma",
  },
];

function pythonCsv(filters, source = records) {
  const directory = mkdtempSync(join(tmpdir(), "atlas-csv-parity-"));
  try {
    const catalogPath = join(directory, "resources.json");
    writeFileSync(catalogPath, JSON.stringify(source), "utf8");
    const program = process.env.PYTHON || (process.platform === "win32" ? "py" : "python3");
    const prefix = !process.env.PYTHON && process.platform === "win32" ? ["-3"] : [];
    const args = [
      ...prefix, "scripts/atlas.py", "--catalog", catalogPath, "search", filters.query || "",
      ...(filters.category ? ["--category", filters.category] : []),
      ...(filters.kind ? ["--kind", filters.kind] : []),
      ...(filters.matchMode === "any" ? ["--match", "any"] : []),
      "--limit", String(Math.max(1, source.length)), "--csv",
    ];
    const result = spawnSync(program, args, { cwd: ROOT, encoding: "utf8" });
    assert.equal(result.error, undefined, String(result.error));
    assert.equal(result.status, 0, result.stderr);
    return result.stdout;
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
}

test("Python CLI and browser CSV are byte-for-byte aligned for full and filtered results", () => {
  for (const filters of [
    { query: "" },
    { query: "guide" },
    { query: "Alpha Beta", matchMode: "any" },
    { query: "Alpha Beta", matchMode: "all" },
    { query: "missing", matchMode: "any" },
    { query: "missing" },
    { query: "", category: "programming-languages" },
    { query: "", category: "web-development" },
  ]) {
    const browser = resourcesToCsv(searchResources(records, filters));
    assert.equal(pythonCsv(filters), browser, JSON.stringify(filters));
  }
});

test("CSV parity includes quotes, Unicode, and neutralized formula prefixes", () => {
  const csv = pythonCsv({ query: "" });
  assert.ok(csv.includes('"A ""quoted"", field"'));
  assert.ok(csv.includes('"\'\t+SUM(1,2)"'));
  assert.ok(csv.includes("Café and emoji 🚀"));
  assert.ok(csv.endsWith("\r\n"));
});

test("CSV formula protection agrees for Unicode whitespace and control prefixes", () => {
  const prefixes = [
    "", ...Array.from({ length: 33 }, (_, i) => String.fromCodePoint(i)),
    "\u0085", "\u00a0", "\u1680",
    ...Array.from({ length: 11 }, (_, i) => String.fromCodePoint(0x2000 + i)),
    "\u2028", "\u2029", "\u202f", "\u205f", "\u3000", "\ufeff",
    "\t\u0085\ufeff ",
  ];
  const dangerous = prefixes.flatMap((prefix) =>
    ["=", "+", "-", "@"].map((marker) => prefix + marker + "example"));
  const ordinary = ["plain", "value=example", "\u0085ordinary", "\ufeffordinary", "\u200b=example"];
  const source = [...dangerous, ...ordinary].map((summary, i) => ({
    ...base, id: "entry-" + i, name: "Entry " + String(i).padStart(3, "0"), summary,
  }));
  const browser = resourcesToCsv(searchResources(source, {}));
  assert.equal(pythonCsv({}, source), browser);
  for (const value of dangerous) {
    assert.ok(browser.includes("\"'" + value + "\""), "not protected: " + JSON.stringify(value));
  }
  for (const value of ordinary) {
    assert.ok(browser.includes("\"" + value + "\""), "unexpected mutation: " + JSON.stringify(value));
  }
});

test("real catalog search and CSV order agree for technical queries and filters", () => {
  const source = JSON.parse(readFileSync(join(ROOT, "data/resources.json"), "utf8"));
  for (const filters of [
    { query: "" },
    { query: "C" },
    { query: "C++" },
    { query: "C#" },
    { query: "C++ C#", matchMode: "any" },
    { query: "Rust Python", matchMode: "any" },
    { query: "rust python", matchMode: "all" },
    { query: "RUST rust Python", matchMode: "any" },
    { query: "Rust Python python", matchMode: "all" },
    { query: "C++ C++ C#", matchMode: "any" },
    { query: "cpp-msvc" },
    { query: "machine learning" },
    { query: "java", category: "programming-languages" },
    { query: "", category: "programming-languages", kind: "official-docs" },
    { query: "C++ impossible-query" },
  ]) {
    assert.equal(pythonCsv(filters, source), resourcesToCsv(searchResources(source, filters)),
      JSON.stringify(filters));
  }
});

test("Unicode and punctuation ties use the same deterministic ordering", () => {
  const source = [
    ["b", "Éclair"], ["z", "Zoo"], ["a", "éclair"],
    ["cpp", "C++"], ["c", "C"], ["sharp", "C#"],
    ["street", "Straße"], ["sigma", "Σίγμα"], ["astral", "𐐀 title"],
  ].map(([id, name]) => ({ ...base, id, name, summary: "A useful reference" }));
  for (const query of ["", "C", "C++", "C#", "eclair", "straße", "Σίγμα", "𐐀"]) {
    const filters = { query };
    assert.equal(pythonCsv(filters, source), resourcesToCsv(searchResources(source, filters)), query);
  }
});
