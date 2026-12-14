/**
 * Dependency-free, pure catalog search logic shared by the browser and tests.
 * The browser reads the existing repository JSON; no additional API is required.
 */
const FIELD_WEIGHTS = [
  ["name", 8],
  ["subcategory", 5],
  ["id", 4],
  ["summary", 3],
  ["category", 2],
  ["kind", 1],
];

export function normalizeText(value) {
  const text = String(value ?? "")
    .normalize("NFKD")
    .replace(/\p{M}/gu, "")
    .toLowerCase();
  return (text.match(/(?<![\p{L}\p{N}_])c(?:\+\+|#)|[\p{L}\p{N}_]+/gu) ?? []).join(" ");
}

function matchesToken(token, text) {
  if ([...token].length === 1 || token === "c++" || token === "c#") {
    return text.split(" ").includes(token);
  }
  return text.includes(token);
}

// Compare Unicode code points rather than locale-dependent collation. Python
// compares strings by code point, so this keeps tied result ordering aligned.
function compareCodePoints(a, b) {
  const left = Array.from(a, (ch) => ch.codePointAt(0));
  const right = Array.from(b, (ch) => ch.codePointAt(0));
  for (let i = 0; i < Math.min(left.length, right.length); i++) {
    if (left[i] !== right[i]) return left[i] - right[i];
  }
  return left.length - right.length;
}

export function searchResources(records, filters = {}) {
  const query = String(filters.query ?? "");
  const category = String(filters.category ?? "");
  const kind = String(filters.kind ?? "");
  const matchMode = filters.matchMode === "any" ? "any" : "all";
  const tokens = normalizeText(query).split(" ").filter(Boolean);
  const matches = [];

  for (const entry of records) {
    if (category && entry.category !== category) continue;
    if (kind && entry.kind !== kind) continue;
    const fields = FIELD_WEIGHTS.map(([key, weight]) => [normalizeText(entry[key]), weight]);
    const tokenScores = tokens.map((token) => Math.max(0, ...fields
      .filter(([text]) => matchesToken(token, text))
      .map(([, weight]) => weight)));
    // Empty queries return all filtered entries in either mode.
    if (tokens.length && (matchMode === "any"
      ? !tokenScores.some((score) => score > 0)
      : tokenScores.some((score) => score === 0))) continue;
    const score = tokenScores.reduce((sum, weight) => sum + weight, 0);
    matches.push({ entry, score });
  }

  matches.sort((a, b) => b.score - a.score
    || compareCodePoints(a.entry.name.toLowerCase(), b.entry.name.toLowerCase())
    || compareCodePoints(a.entry.id, b.entry.id));
  return matches.map(({ entry }) => entry);
}

export function parseFilters(search) {
  const params = new URLSearchParams(search);
  return {
    // A search input strips CR/LF on assignment. Preserve word boundaries
    // before restoring an externally supplied permalink.
    query: (params.get("q") ?? "").replace(/\r\n?|\n/g, " ").slice(0, 120),
    category: (params.get("category") ?? "").slice(0, 80),
    kind: (params.get("kind") ?? "").slice(0, 80),
    matchMode: params.get("match") === "any" ? "any" : "all",
  };
}

export function filtersToQuery(filters, comparisonIds = []) {
  const params = new URLSearchParams();
  if (filters.query?.trim()) params.set("q", filters.query.trim());
  if (filters.category) params.set("category", filters.category);
  if (filters.kind) params.set("kind", filters.kind);
  if (filters.matchMode === "any") params.set("match", "any");
  const selection = [...new Set(comparisonIds)]
    .filter((id) => typeof id === "string" && /^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/.test(id))
    .slice(0, 3);
  if (selection.length) params.set("compare", selection.join(","));
  const result = params.toString();
  return result ? "?" + result : "";
}

const CSV_COLUMNS = [
  "id", "name", "category", "subcategory", "kind", "summary", "url", "verified_on",
];

function csvCell(value) {
  let text = String(value ?? "");
  // Neutralize formula-like data before it is opened by spreadsheet software,
  // including leading whitespace before a formula marker.
  if (/^[\s\u0000-\u001f]*[=+\-@]/u.test(text)) text = "'" + text;
  return '"' + text.replaceAll('"', '""') + '"';
}

/** Export the supplied matches in their existing search/display order. */
export function resourcesToCsv(records) {
  const rows = [CSV_COLUMNS.map(csvCell).join(",")];
  for (const record of records) {
    rows.push(CSV_COLUMNS.map((field) => csvCell(record[field])).join(","));
  }
  return rows.join("\r\n") + "\r\n";
}

/**
 * Sanitize user-selected IDs against the active catalog. Ordering is intentional:
 * a comparison is a reader's shortlist, not a curated ranking.
 */
export function sanitizeComparisonIds(ids, records, limit = 3) {
  const available = new Set(records.map((record) => record.id));
  const selected = [];
  for (const id of ids) {
    if (typeof id !== "string" || !/^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/.test(id)) continue;
    if (available.has(id) && !selected.includes(id)) selected.push(id);
    if (selected.length >= limit) break;
  }
  return selected;
}

/** Ignore unknown, duplicate, or excessive IDs supplied by an untrusted URL. */
export function parseComparison(search, records) {
  const raw = new URLSearchParams(search).get("compare") ?? "";
  return sanitizeComparisonIds(raw.slice(0, 2048).split(","), records);
}

export function countBy(records, field) {
  return [...records.reduce((counts, item) => {
    const value = item[field];
    counts.set(value, (counts.get(value) ?? 0) + 1);
    return counts;
  }, new Map()).entries()].sort(([a], [b]) => a.localeCompare(b, "en"));
}
