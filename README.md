# wines

Wine lookup for the restaurant wine-list assistant ([planning issue #1](https://github.com/choonkiatlee/wines/issues/1)). **Use `VivinoAlgoliaClient` as the primary data source.** Its search, vintage resolution and profiles use Vivino's own Algolia index exclusively; no website API calls are needed.

## Wine Assistant for ChatGPT

Use the [Wine Assistant plugin](plugins/wine-assistant/) to extract menu or bottle-label photos into a shareable wine comparison link.

- **Marketplace:** add `https://github.com/choonkiatlee/wines` in supported clients (Codex: `codex plugin marketplace add choonkiatlee/wines`), then install **Wine Assistant** from **Wine Tools**. Managed ChatGPT workspace admins can import the repository and receive daily syncs; see the [marketplace setup guide](plugins/wine-assistant/README.md#github-marketplace-supported-clients--managed-workspaces).
- **ZIP fallback:** [Download the latest plugin ZIP](https://github.com/choonkiatlee/wines/releases/latest/download/wine-assistant.zip) and import it via **Plugins → Add ZIP file** in ChatGPT web when available.
- [Open the wine comparison page](https://choonkiatlee.github.io/wines/).
- [Release notes](https://github.com/choonkiatlee/wines/releases/latest). New versions are published automatically when plugin source changes land on master; ZIP-imported copies must be updated manually.

## Primary client

```ts
import { VivinoAlgoliaClient } from './src/index.ts';

const vivino = new VivinoAlgoliaClient();
const { candidates } = await vivino.searchWines('Opus One', 5);
// Verify the producer/cuvée before selecting a candidate. Do not blindly take the first hit.
const selected = candidates.find(w => w.id === 1911534);
if (!selected) throw new Error('Expected wine not found');

const profile = await vivino.getProfileForYear(selected.id, 2022);
console.log(profile.ratings.vintage);     // { average, count, reviewsCount }, or null
console.log(profile.ratings.allVintages); // separately labelled overall rating
console.log(profile.description);        // { scope: 'wine', text }, or null
console.log(profile.sourceUrl, profile.retrievedAt);

// No vintage on the menu? Keep the profile at wine level:
const overall = await vivino.getProfile(selected.id);
// overall.vintage === null; overall.ratings.vintage === null
```

| Method | Returns |
|---|---|
| `searchWines(query, limit?)` | Candidate wines and total hits; limit 1–20, default 10 |
| `getWine(wineId)` | Raw indexed wine metadata and vintages, including their statistics |
| `resolveVintage(wineId, year)` | Exact indexed wine/year/vintage IDs |
| `getProfile(wineId)` | Normalised wine-level profile; takes a **wine ID** |
| `getProfileForYear(wineId, year)` | Exact-vintage profile from **one index lookup** |

Profiles include identity, region/country, alcohol, closure, image, grape/food/style IDs, ratings and sample sizes, wine-level description, retrieval time and source URL. `indexUpdatedAt` preserves the index's `updated_at` field; it is not a guarantee that every rating was refreshed at that time. Unavailable metadata and counts stay null. `vintageCounts` preserves known counts even when a score is below threshold. Description text is a source description, not a community taste aggregate or a vintage-specific tasting note.

Candidate search is not identity verification. Missing exact years and ambiguous year entries are rejected; another year or U.V. is never substituted. Below-threshold, explicitly invalid and all-vintage fallback scores are not presented as exact-vintage ratings. The index contains noisy historical entries: an indexed vintage is not proof a wine was produced in that year.

## MVP scope

Use **menu price + verified wine/vintage + rating + rating count + review count + wine description/image** for the comparison table. Rating counts and written-review counts are distinct. The index supplies grape, food-pairing and style IDs, not names for those fields; retain IDs until an explicit mapping is available.

The inspected index records do not contain review text, numeric acidity/tannin/body scores, community flavour mention statistics, merchant offers or market prices. Keep these unavailable rather than deriving them from a description. Restaurant prices come from menu extraction. Do not infer taste scores or fabricate retailer value comparisons.

Algolia credentials are Vivino's publicly embedded application ID/search-only key and `WINES_prod` index, not MCP credentials. They remain internal to the concrete client; no caller credentials, generic resolver or configuration layer is required. An optional injected `fetch` supports tests and caller-controlled request policies. No retries are performed after HTTP errors.

## Producer statistics (same Algolia wine record)

The `VivinoAlgoliaClient` now exposes producer information already embedded in
each wine's indexed `winery` object. The **full** `getProfile()` and
`getProfileForYear()` responses include a normalized `winery` summary with
`id`, `name`, `ratingAverage`, `ratingCount`, and `winesCount` (nullable).
The rating is **Vivino's own producer average** across its reviews, **not** a
new average computed from a sample of wines. No additional request is made to
include these fields in an existing wine profile.

```ts
const wine = await vivino.getProfile(1100125);
console.log(wine.winery);
// e.g. { id: 2606, name: 'G.D. Vajra',
//   ratingAverage: 4.0, ratingCount: 162821, winesCount: 28 }

// Standalone helper when all you want is the winery data for a known wine:
const winery = await vivino.getWineryStats(1100125); // 1 indexed wine GET

// Opt-in: retrieve *individual wines* of that producer by exact winery ID.
const page = await vivino.listWineryWines(2606, 0, 100);
const top = page.wines
  .filter(w => w.statistics?.status === 'Normal' &&
    (w.statistics?.ratings_count ?? 0) >= 20)
  .sort((a, b) =>
    (b.statistics?.ratings_average ?? 0) - (a.statistics?.ratings_average ?? 0));
```

`listWineryWines(wineryId, page = 0, limit = 100)` uses Algolia's
`numericFilters: ['winery.id=…']`; it returns `{ wineryId, page, total,
pages, wines }`. The filter was live-verified on 7 November 2026 for G.D. Vajra
(ID 2606): exactly 28 producer-owned wines. Fetch additional pages explicitly
before calculating a catalog-wide highest rating; do not assume the first
page covers all wines. Rating counts should be considered when comparing wines.
`getWineryStats` requires a *wine ID*, while `listWineryWines` requires
a *winery ID*.

**Pages UI:** The results table and full-screen wine detail view show producer
rating, rating count and catalog size alongside the wine-level rating when
available. They use `profile.winery` from the **existing** `enrichWines({
returnAll: true })` flow. Opening a wine, switching a candidate and displaying
producer data do not call `getWineryStats` or `listWineryWines`. Unknown
upstream fields are omitted, not zero-filled. The compact enrichment response
remains unchanged.

## Multi-candidate menu enrichment

`enrichWines` wraps the primary Algolia client with candidate search, lightweight ranking, and exact-vintage/overall rating fallback. It returns 0–3 candidates for each input (in the original order), leaving final menu identification to the external LLM.

```ts
import { enrichWines } from './src/index.ts';

const result = await enrichWines([
  { name: 'Fanny Sabre Anatole', type: 'red' },
  { name: 'Opus One', year: 2022 },
]);
const full = await enrichWines([{ name: 'Opus One', year: 2022 }], { returnAll: true });
```

`type` is optional: `red`, `white`, `rose`, `sparkling`, `dessert`, or `fortified`. If supplied, indexed candidates with a **known conflicting** Vivino type are excluded, while missing or unfamiliar type IDs stay eligible. The output schema and behaviour without `type` are unchanged. See [the pipeline design and regression benchmark](docs/enrichment.md).

## Experimental website enrichment

The existing `VivinoClient` remains available for compatibility and optional experiments with `getVintage`, `getTastes`, `getReviews`, `getReviewsWithFlavors`, `getPageInformation`, `getPrices` and `getCheckoutPrices`. Its discovery methods delegate to the same Algolia client. Its `getProfile(vintageId)` and `getProfileForYear` still use website APIs; **these are not the primary profile methods**. The two clients intentionally have different `getProfile` identifier semantics, so choose the class explicitly.

Website data worked from the development environment but native Node requests returned CloudFront403 on GitHub Actions. A separate curl diagnostic succeeded, while a later HTTP/TLS matrix found no working configuration. Access remains environment-dependent; website enrichment and TLS experiments are not dependencies of the MVP. Taste data are wine-level; prices require market/currency, merchant, vintage and bottle-size context.

Evidence: [first Actions check](https://github.com/choonkiatlee/wines/actions/runs/41795762655), [HTTP diagnostic](https://github.com/choonkiatlee/wines/actions/runs/41814189580), [TLS matrix](https://github.com/choonkiatlee/wines/actions/runs/41814793769). These were one-off experiment branches, not recurring CI.

## Standalone Sainsbury’s grocery client

`@choonkiatlee/sainsburys-client` reads the public online grocery catalogue.
Pass a grocery category path and a one-based page number. The response includes
native products, source pagination counts, and a UTC retrieval timestamp.
Pagination includes the current page, total pages, total products and records
returned. Product fields beyond `product_uid` and `name` retain their native
values and can be narrowed by the caller.

```ts
import { SainsburysClient } from '@choonkiatlee/sainsburys-client';

const sainsburys = new SainsburysClient();
const category = '/groceries/browse/beer-wine-and-spirits/wine/c:1019462';
const { products, pagination } = await sainsburys.listCategoryPage(category, { page: 1 });
console.log(products[0]?.product_uid, pagination);
```

The client uses the no-store online context. Prices, promotions and product
URLs are returned as supplied by Sainsbury’s. The normalised wine-list adapter lives separately in
[`@choonkiatlee/retailer-ingestion`](packages/retailer-ingestion/), tracked by
[issue #29](https://github.com/choonkiatlee/wines/issues/29). It maps one raw
Wine category page into retailer-scoped wine records, preserves the unfiltered
source total, and distinguishes regular prices from public and Nectar offers.
See the [package README](packages/retailer-ingestion/README.md) for the pure
mapping API and its pricing caveats. It never calls Vivino.

To check a live category, run
`node --experimental-strip-types scripts/check-sainsburys-catalogue.mjs`.
The script defaults to Wine and accepts another grocery category path as its
first argument. It checks raw SKU uniqueness against the reported total.

## Validation

```sh
npm install
npm run typecheck
npm test
```

Node 22.16+ is required. Tests are offline with mocked HTTP responses, including a guard that primary profiles never call `www.vivino.com`. No recurring live workflow is installed. These unofficial index and website schemas can change; live checks are separate from deterministic tests. Publicly embedded credentials alone do not establish data-reuse rights; access for this investigation was authorised by the user.

Primary client live verification: [GitHub Actions, 4 November 2026](https://github.com/choonkiatlee/wines/actions/runs/41855364544) passed all five indexed requests (search, wine read, resolution, overall profile, exact-year profile) with HTTP 200 and no website calls. Opus One 2022 returned 4.5/513 ratings/140 reviews. The final fallback-count regression guard was verified offline afterward; the final local suite has 36 passing tests.


## Standalone Vivino client and browser playground

The Vivino provider is a **separate TypeScript subproject** in `packages/vivino-client/`.
Its entry point is `packages/vivino-client/src/index.ts`, and it does not depend
on the UI. The root `src/enrichment.ts` consumes the provider and contains
wine-name matching/ranking logic. `src/index.ts` remains a compatibility
entry point for existing scripts/tests. The static website lives entirely
inside `apps/pages/`, which imports `enrichWines` and does no matching itself.

```text
packages/vivino-client/src/   # independent VivinoAlgoliaClient/VivinoClient
src/                          # enrichment library + backwards-compatible exports
apps/pages/                   # static, browser-only Vite playground
.github/workflows/pages.yml   # build/test on PR; deploy on master
```

Local setup (Node >=22.16):

```sh
npm install
npm run typecheck && npm test
npm run pages:dev
npm run pages:build
```

After merging the Pages workflow, go to **Settings → Pages → Build and
deployment → Source → GitHub Actions**. The workflow publishes the `apps/pages/dist`
bundle on changes to `master`. Expected site once configured:
https://choonkiatlee.github.io/wines/

This is **not a server-side JSON API**: the page executes the existing
`enrichWines()` library inside a browser. Use **Check browser → Algolia**
first to verify third-party CORS/preflight permissions; successful Node/Actions
requests do not prove browser access. If blocked, the browser cannot work
around CORS and a small server-side HTTP adapter would be necessary.
The bundled search-only Algolia credentials are visible to page visitors.
Provider reuse permissions, quotas, and availability remain separate concerns.

### Reviewing matches in Pages

The Pages playground deliberately shows **one row per input**, rather than every
candidate or full normalized JSON. Opening a row reveals the source wine image,
description, vintage-vs-overall rating scope, metadata, and up to three ranked
candidate choices. Choosing another candidate updates only that row without
making additional requests. `None of these` marks a row unresolved. The first
candidate is an unverified suggestion until explicitly chosen; selections are
browser-local and reset when the page reloads or a new enrichment runs.

## Menu-price deep links (Issue #20)

The Pages app imports wine lists from an LLM-generated URL fragment. The input has an optional **numeric** `menuPrice` field; `metadata` is for other notes and does not contain prices. Currency is not inferred.

```ts
const wines = [
  { name: "G.D. Vajra Barbera d'Alba", year: 2022, type: 'red',
    menuPrice: 58, metadata: { serving: 'bottle' } },
  { name: 'Opus One', year: 2021, menuPrice: 420 },
];
const url = 'https://choonkiatlee.github.io/wines/#wines=' +
  encodeURIComponent(JSON.stringify(wines)) + '&autorun=true';
```

`autorun=true` triggers the existing enrichment submission; without it, the list is merely prepopulated. The default sort is Vivino rating descending. On-page sorting offers **menu price ascending/descending**, rating, type and original order, with missing values last. Menu price belongs to the original menu entry and never participates in wine matching or changes when a user selects another candidate.

`Copy share link` uses gzip/base64url compression (`#z=...`) when shorter; an LLM can construct `#wines=<URL-encoded JSON>` directly. Limits are 1–60 wines, 24 KB decoded input, 16,000-character incoming fragments and an 8,000-character share-link budget. Longer lists may need to be split. Never put private data into these shareable URL fragments. Existing links using `metadata.menuPrice` are **not** converted to the new field; regenerate them using top-level `menuPrice`.

The website remains static and calls `enrichWines()` in the browser; the Vivino client and matching library do not use menu prices. Browser CORS restrictions and upstream request quotas still apply, especially for 60-wine lists.

### Optional short descriptions in Pages

The shortlist always shows a tasting-notes column (no toggle),
using a short excerpt of the selected candidate's derived tasting notes.
If there are no detected tasting notes, it falls back to a labelled excerpt
of Vivino's general description; unavailable descriptions are explicit.
The detail view shows both the selected derived notes and the **complete source
description**, without truncation. On narrow screens, the results become
vertically stacked, single-column wine cards with no horizontal scrolling,
and the detail view is a full-screen, keyboard-accessible native dialog.
Changing candidate updates its row's note. No changes to the standalone
Vivino client, matching algorithm, or compact API response.

## Rule-based tasting-note extraction

`enrichWines()` now returns `derived: { tastingNotes: string | null }` on
**each compact match** and **each full `returnAll: true` match**. Example:

```json
{
  "name": "Example Wine",
  "description": "A family-owned estate. Aromas of black cherry and violet. Silky tannins and a long finish.",
  "derived": {
    "tastingNotes": "Aromas of black cherry and violet. Silky tannins and a long finish."
  }
}
```

This is a deterministic, source-faithful **sentence selection** from Vivino's
original `description.text`, using sensory-word and tasting-phrase rules with
penalties for winery history, vineyard and winemaking background. It does
**not** invent flavours, paraphrase, or invoke any LLM. A null `tastingNotes`
indicates insufficient source sensory evidence. Negations remain part of the
source sentence. The complete original description remains untouched in full
profiles; compact `description` retains its existing shortened behaviour.

`packages/vivino-client` remains standalone and returns only provider data.
The extractor is `src/derived-tasting.ts`. The Pages wine-notes column prefers
`derived.tastingNotes`, falls back to a normal source-description excerpt
where no notes were detected, and always shows the original full description
in the detail card. Rule-based extraction is an aid to scanning, not a verified
sensory analysis; classification can be imperfect.
