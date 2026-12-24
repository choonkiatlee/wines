---
name: wine-menu
"description": "Use when the user shares restaurant wine menus OR photographs of one or several wine bottle labels, wine shelves or displays, and wants identified wines, vintages, shelf/menu prices, or an Open in Pages link."
---

# Wine Menu and Bottle Labels — extraction + replaceable destination

Help the user turn restaurant wine menus **or single/multiple bottle label photographs** into a validated link for their existing wine-comparison website. Use the host ChatGPT model's native image/PDF/text understanding. **Do not call Vivino or run another LLM to extract the menu.**

## Stage 1 — Extract exactly once, independent of output

Detect input context before extraction: wine list/menu, **single bottle**, or **multiple bottles on a shelf/display** (possibly with price cards). For bottle-label photos, apply [`references/bottle-labels.md`](references/bottle-labels.md) as **image-specific reading guidance**. The same [`references/input-contract.md`](references/input-contract.md) and exactly the same `WineInput[]` output apply for every input type. Bottles do **not** need a visible price to be included; omit `menuPrice` when there is no confident numeric shelf price. Do not run a second extraction step for bottles.

1. Read all supplied photos/pages/text in order. For menus, pay attention to multi-column layout, headings and prices. For bottle displays, match each legible **front bottle label** to its own shelf/card text by spatial position, not mere proximity; ignore tasting-note prose and decorative/rear bottles. Deduplicate repeated/overlapping photos of the same bottle. Do not mistake headings or food items for wine listings.
2. Produce one **canonical `WineInput[]`**, following [`references/input-contract.md`](references/input-contract.md). Every record has `name`; add `year`, `type` and **top-level numeric `menuPrice`** only when supported by the image/text. Keep original order and each price attached to the correct wine. Capture producer plus cuvée where available. Do not fabricate unknown wine names, years or prices.
3. Extract a **single unambiguous numeric amount** as `menuPrice` (for example, `£58` → `58`, `£ 18.50 / 125ml` → `18.5` with optional `metadata.serving: "125ml"`, and `£2,750` → `2750`). Currency symbols are removed, not inferred or converted; do not store prices in `metadata.menuPrice`. Keep non-price context such as `serving` or `section` in `metadata` where clearly identified. When multiple prices per wine are shown without a single clear intended value, leave `menuPrice` absent and briefly flag it instead of choosing one arbitrarily, turning it into a string, or inventing extra wine entries. Omit unknown fields rather than filling with guesses or nulls. If any menu rows or bottle labels are illegible, briefly indicate uncertainty without manufacturing records.
4. Check the number of entries and page boundaries before handing off. Do not silently truncate a long list. A menu or bottle shelf can contain more than 60 entries; extraction still covers all of them, then the destination splits into ordered chunks of at most 60 as needed.
5. Store the canonical array within the current turn's working context as the **only data handoff**. Do not add URL fragments, percent escapes, match IDs, Vivino ratings, sort settings, transport fields or API-specific properties to these records.

## Stage 2 — Route canonical records to a destination

Default V1: **Deeplink destination**. If the user explicitly requests extraction only, show the canonical records instead and do not generate a URL. A future direct enrichment API may be another destination, but is *not yet implemented here* and must not be simulated.

For the Pages destination, run the bundled deterministic standard-library Python helper [`scripts/deeplink.py`](scripts/deeplink.py) **if the chat runtime provides Python or a file/script execution tool**:

```bash
python3 skills/wine-menu/scripts/deeplink.py < /path/to/canonical-wines.json
```

The input is precisely the canonical array serialized as UTF-8 JSON. The helper validates the Pages contract, compresses if shorter, checks the URL budget and prints `{"url":"https://...", "compressed":true|false, "count":N}`. By default it adds `autorun=true`; only use `--no-autorun` if the user asks to review inputs before enrichment. Do not add sort/filter URL parameters. If executing in a workspace with a different skill root, locate this package's `scripts/deeplink.py` via the installed plugin resource; do not assume the example path is the current working directory. If necessary, load the bundled script contents into an available Python environment without editing them.

For more than 60 wines, split the *same extracted array* into consecutive groups of at most 60; generate one link per group and tell the user the original count. If an individual group exceeds the 8,000-character link limit, split it further; never drop records or trim names/prices without approval. If a single wine is too large for the Pages schema, report which entry and why rather than inventing a shorter version.

If **no deterministic code execution is available**, do **not** hand-escape large JSON, claim compressed output, or invent a validated URL. Return the complete `WineInput[]` (or an attached JSON file if supported), explain that URL encoding requires a code-capable session, and offer the Pages app's own JSON editor as the fallback. Never claim the plugin's skill itself is an executable MCP tool.

## User-visible result

When a URL was actually generated, keep it concise: `Extracted N wines — [Open in Pages](GENERATED_URL)`. For multiple links, label them Part 1, Part 2 etc. Mention ambiguous/unreadable menu entries or bottle labels briefly if necessary. Do not show a giant JSON dump unless requested. The URL contains shareable menu data; do not include secrets or private customer data. Clicking the URL, rather than producing it, triggers the website to load the inputs; `autorun=true` asks Pages to run its existing enrichment flow.

## Destination independence

The extraction process above ends at `WineInput[]`. Adding a future MCP/API destination should change **only Stage 2**, passing the identical records to `enrichWines(wines)` (or equivalent). The future output can show candidate ratings and descriptions with original menu prices by input index; never re-read, re-prompt or rebuild the extraction logic.
