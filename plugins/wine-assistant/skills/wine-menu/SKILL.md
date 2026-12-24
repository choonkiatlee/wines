---
name: wine-menu
"description": "Use when the user shares restaurant wine menus OR photographs of one or several wine bottle labels, wine shelves or displays, and wants identified wines, vintages, shelf/menu prices, or an Open in Pages link."
---

# Wine Menu and Bottle Labels — extraction + replaceable destination

Help the user turn restaurant wine menus **or single/multiple bottle label photographs** into a shareable link for their existing wine-comparison website. Use the host ChatGPT model's native image/PDF/text understanding. **Do not call Vivino or run another LLM to extract the menu.**

## Stage 1 — Extract exactly once, independent of output

Detect input context before extraction: wine list/menu, **single bottle**, or **multiple bottles on a shelf/display** (possibly with price cards). For bottle-label photos, apply [`references/bottle-labels.md`](references/bottle-labels.md) as **image-specific reading guidance**. The same [`references/input-contract.md`](references/input-contract.md) and exactly the same `WineInput[]` output apply for every input type. Bottles do **not** need a visible price to be included; omit `menuPrice` when there is no confident numeric shelf price. Do not run a second extraction step for bottles.

1. Read all supplied photos/pages/text in order. For menus, pay attention to multi-column layout, headings and prices. For bottle displays, match each legible **front bottle label** to its own shelf/card text by spatial position, not mere proximity; ignore tasting-note prose and decorative/rear bottles. Deduplicate repeated/overlapping photos of the same bottle. Do not mistake headings or food items for wine listings.
2. Produce one **canonical `WineInput[]`**, following [`references/input-contract.md`](references/input-contract.md). Every record has `name`; add `year`, `type` and **top-level numeric `menuPrice`** only when supported by the image/text. Keep original order and each price attached to the correct wine. Capture producer plus cuvée where available. Do not fabricate unknown wine names, years or prices.
3. Extract a **single unambiguous numeric amount** as `menuPrice` (for example, `£58` → `58`, `£ 18.50 / 125ml` → `18.5` with optional `metadata.serving: "125ml"`, and `£2,750` → `2750`). Currency symbols are removed, not inferred or converted; do not store prices in `metadata.menuPrice`. Keep non-price context such as `serving` or `section` in `metadata` where clearly identified. When multiple prices per wine are shown without a single clear intended value, leave `menuPrice` absent and briefly flag it instead of choosing one arbitrarily, turning it into a string, or inventing extra wine entries. Omit unknown fields rather than filling with guesses or nulls. If any menu rows or bottle labels are illegible, briefly indicate uncertainty without manufacturing records.
4. Check the number of entries and page boundaries before handing off. Do not silently truncate a long list. A menu or bottle shelf can contain more than 60 entries; extraction still covers all of them, then the destination splits into ordered chunks of at most 60 as needed.
5. Store the canonical array within the current turn's working context as the **only data handoff**. Do not add URL fragments, percent escapes, match IDs, Vivino ratings, sort settings, transport fields or API-specific properties to these records.

## Stage 2 — Route canonical records to a destination

Default V1: **Deeplink destination**. If the user explicitly requests extraction only, show the canonical records instead and do not generate a URL. A future direct enrichment API may be another destination, but is *not yet implemented here* and must not be simulated.

**Generate the plain Pages link directly by default. No code execution, Python script, browser visit, network call, or separate validation step is required.** Serialize the canonical array as compact JSON and URL-encode that JSON as a single fragment parameter:

```text
https://choonkiatlee.github.io/wines/#wines=<percent-encoded JSON>&autorun=true
```

Encode UTF-8 bytes and preserve the entire JSON array. Percent-encode reserved characters inside the payload, including spaces, quotes, brackets, braces, ampersands, literal plus signs, percent signs, hashes, and Markdown-sensitive parentheses. Leave the fragment's `#wines=` and `&autorun=true` delimiters unencoded. Never encode the payload twice. For example, this illustrative record:

```json
[{"name":"Bérêche & Fils (Brut) + Réserve","type":"sparkling","menuPrice":58}]
```

becomes:

```text
https://choonkiatlee.github.io/wines/#wines=%5B%7B%22name%22%3A%22B%C3%A9r%C3%AAche%20%26%20Fils%20%28Brut%29%20%2B%20R%C3%A9serve%22%2C%22type%22%3A%22sparkling%22%2C%22menuPrice%22%3A58%7D%5D&autorun=true
```

You may construct the encoded link directly in the response, even if no execution tools are available. Where convenient, use a standard URL encoder (e.g. JavaScript `encodeURIComponent(JSON.stringify(wines))` with Markdown-sensitive punctuation escaped); no validation or execution is necessary before returning it. **Do not require or run the bundled Python helper for ordinary short links.** Pages itself parses and validates the payload when the recipient opens the link.

For more than 60 wines, split the *same extracted array* into consecutive groups of at most 60. Aim to keep each complete link around 8,000 characters or less; for long lists, use smaller groups as needed. Never silently truncate records or trim original wine names/prices. If convenient for a long list, optionally use the bundled standard-library Python helper [`scripts/deeplink.py`](scripts/deeplink.py) to choose a shorter compressed URL; it is not a prerequisite. If you cannot faithfully encode a particular payload, split it further or offer the original JSON for the Pages input editor rather than invent a compressed or working link.

**Optional review or validation:** if the user asks to review inputs, use `&autorun=false` instead, which imports and validates in Pages without enrichment. Only if the user explicitly requests pre-validation and a browser is available, open that review link and read the import status, correct any encoding errors, then provide the requested link. If browser access is unavailable, provide the review link for the user to open. An HTTP fetch of the URL will not execute the static site's validation. Never claim the link was successfully tested unless it actually was.

## User-visible result

When returning a URL, keep it concise: `Extracted N wines — [Open in Pages](GENERATED_URL)`. For multiple links, label them Part 1, Part 2 etc. Mention ambiguous/unreadable menu entries or bottle labels briefly if necessary. Do not show a giant JSON dump unless requested. The URL contains shareable menu data; do not include secrets or private customer data. Clicking the URL, rather than producing it, triggers the website to load the inputs; `autorun=true` asks Pages to run its existing enrichment flow.

## Destination independence

The extraction process above ends at `WineInput[]`. Adding a future MCP/API destination should change **only Stage 2**, passing the identical records to `enrichWines(wines)` (or equivalent). The future output can show candidate ratings and descriptions with original menu prices by input index; never re-read, re-prompt or rebuild the extraction logic.
