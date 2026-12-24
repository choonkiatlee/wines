# Canonical wine input contract — menus and bottle photographs

Source of truth: [`src/enrichment.ts`](https://github.com/choonkiatlee/wines/blob/master/src/enrichment.ts), type `WineEnrichmentInput`, and [`apps/pages/src/deep-link.ts`](https://github.com/choonkiatlee/wines/blob/master/apps/pages/src/deep-link.ts) on `choonkiatlee/wines`.

Applies identically to menus, individual wine bottle labels and multi-bottle shelf photographs. The plugin calls this type `WineInput` for readability. The names are aliases for the same data shape; there is **one** extraction representation for all destinations.

```ts
type WineInput = {
  name: string;
  year?: number;
  type?: 'red' | 'white' | 'rose' | 'sparkling' | 'dessert' | 'fortified';
  menuPrice?: number;
  metadata?: Record<string, string | number | boolean | null>;
};
```

## Field semantics

- `name` required: identify producer and cuvée where legible, preserving distinguishing words, appellation/label details needed for identity. Do not conflate neighboring entries. Do not add guesses from outside knowledge.
- `year` optional: exact four-digit vintage printed on the menu. Omit for NV/non-vintage/unknown; do not insert null/0/guessed years.
- `type` optional: one of the six enum values; infer from an unambiguous section header or direct wine description only. Rosé maps to `rose`. Never assign a type based solely on a guess.
- `menuPrice` optional **number**: non-negative finite restaurant-menu price amount as printed numerically, not an inferred currency or Vivino/retail price. Examples: `£58` → `58`, `£18.50 / 125ml` → `18.5` and `metadata.serving: "125ml"`, `£2,750` → `2750`. Do not change units/currencies or fabricate a conversion. If the source has multiple competing prices for one wine and no unambiguous single value, omit `menuPrice` and flag that ambiguity in prose; never cram multiple prices into a string or arbitrarily select one.
- `metadata` is optional for non-price menu context such as `serving`, `section` or a short note. Never put `menuPrice` in `metadata`; old `metadata.menuPrice` deeplinks are not migrated by Pages. It may have up to 8 short fields, valid identifier-style keys, and flat JSON scalar values; no arrays or nested records. Do not include private customer information in links.

## Output invariants

- One array for **all** readable wines, in original menu order across pages, with genuine separate rows retained. If adjacent photos overlap on the same listing, deduplicate that overlap only.
- No Vivino candidate matching, URL encoding, sorting by rating, API calling or output-specific fields in extraction.
- Do not silently drop unreadable rows; flag uncertain/partially legible entries briefly in prose, while retaining only reliably read records.
- Wine count must equal the array length, not count a heading as a wine.
- V1 Pages limits: 1–60 entries, max 24 KB compact serialized JSON, names max 220 UTF-16 units, max 8 metadata fields per wine, max 220 UTF-16 units per string metadata value. Aim for no more than 8,000 characters per share link; the optional compression helper enforces that budget. Pages performs the actual input validation.

## Example canonical records (illustrative, not inferred from user's photos)

```json
[
  {"name":"G.D. Vajra Barbera d'Alba","year":2022,"type":"red","menuPrice":58},
  {"name":"Bérêche et Fils Réserve Brut","type":"sparkling","menuPrice":18,"metadata":{"serving":"glass"}},
  {"name":"Opus One","menuPrice":420}
]
```

## Destination boundary

`WineInput[]` is a complete piece of extracted data independent of its destination. Conceptually:

- V1 `DeeplinkDestination.handle(wines)` -> plain URL-encoded JSON fragment; Pages validates on import. The optional Python `scripts/deeplink.py` can compress long lists without re-extraction.
- Future `ApiDestination.handle(wines)` -> results; send the **same records** to `enrichWines(wines)` or a compatible MCP tool, without re-extraction. Preserve the top-level `menuPrice` by original array index through candidate selection, sorting and display. Display up to three candidates, rating scope, description, URL and menuPrice; do not assume the top candidate is verified.

Adding the future destination must not change this contract or duplicate the extraction prompts.

## Bottle photograph applicability

Single or multiple bottle labels produce the exact same `WineInput[]`; a legible bottle with no price simply omits `menuPrice`. Associate shelf prices only when the displayed handwritten/paper card clearly belongs to that wine. See [bottle-labels.md](bottle-labels.md) for image-reading guidance, not a separate input schema.
