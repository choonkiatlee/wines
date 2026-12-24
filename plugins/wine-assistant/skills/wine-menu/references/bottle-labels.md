# Bottle-label and shelf-display photo reading

This is context-specific **Stage 1 guidance**, not another extraction schema. Output the *same* canonical `WineInput[]` described in [input-contract.md](input-contract.md), whether the user uploads a **single bottle** photo, **multiple bottles** in one image, several shelf images, or a restaurant wine menu. All URL/API work remains Stage 2.

## Identify bottle entries

1. Inspect the full scene first. Distinguish front-facing bottles from reflected, background, repeated, cropped and partially obscured bottles. Traverse distinct identifiable bottles left-to-right, then top-to-bottom across shelves; across multiple photos, preserve image sequence and deduplicate overlapping images of the same bottle/label. Different legible wines or vintages are separate entries.
2. Read each bottle's **producer/brand, cuvée or expression, grape/style where part of the label, and vintage** from the actual bottle label. Use a corresponding shelf card to supplement ambiguous label text, not to replace a readable contradictory label. A critic sticker, award, tasting note, price tag, origin or bottle size (e.g. 750ml) is not a vintage.
3. Include a bottle **without a shelf price** whenever its wine identity is legible. Set `year` only when a true printed vintage is legible. Set `type` only if the label, displayed section, or an unambiguous wine/grape description supports the canonical wine type. Do not fabricate producer/cuvée/year/type from general knowledge.
4. For a partially visible bottle, include it only if its identity is still confidently identifiable from available label/card text. Otherwise omit the record and briefly report the cropped or unreadable bottle; never fill in the missing name by guessing from similar labels.

## Pair shelf cards with bottles

1. Treat shelf cards as **separate source regions**. Associate each card with a specific bottle using left-right alignment, position directly beneath/in front of a bottle, and agreement of the card's wine name/varietal. Do not blindly apply the nearest visible number or assign a card to two bottles.
2. Extract one **clearly associated, unambiguous non-negative numeric shelf price** as top-level `menuPrice`. For `£23` use `23`; for handwritten `16.80` use `16.8`. The `£`, `$` or `€` symbol is not stored or inferred. **Never put it in `metadata.menuPrice`.**
3. Ignore price-looking numbers that are vintages, bottle volume, scores, awards, alcohol percentages or part of descriptive notes. If a card shows multiple prices without a unique intended amount, or digits are uncertain, leave `menuPrice` out and flag the uncertainty in prose; do not create extra wine records for prices alone.
4. Optional useful context (e.g. bottle size or a clear glass-serving price label) belongs in flat `metadata` under allowed keys. Don't add source coordinates, visual-debug fields, text quotes or invented fields to canonical records.

## Regression/example photo

`tests/fixtures/bottle-display.jpg` illustrates three foreground bottles with three cards, plus a fourth cropped wine at the far right. The complete wines are Quinta de Azevedo Alvarinho Escolha 2024, Soalheiro Alvarinho 2025, and Eradus Sauvignon Blanc 2025; use `tests/fixtures/bottle-display-expected.json` as a manual-review reference. Only two prices are unequivocally clear in this photograph (16.80 and £23); the third handwritten amount appears close to 16 but is less clear, so **leave it absent until verified**, rather than invent precision. The cropped right-side bottle is not confidently readable as a complete wine identity.

The fixture is a human-reviewed target, **not** evidence that an offline test can understand images. Verify visual extraction interactively in ChatGPT on this image and single-bottle crops; the unit tests verify only schema/serialization and instruction packaging.
