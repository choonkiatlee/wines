# Wine Assistant — ChatGPT plugin

A skills-only plugin that reads restaurant wine menus **and single/multiple bottle labels** using ChatGPT's native understanding, creates canonical `WineInput[]` with optional numeric top-level `menuPrice`, and produces a shareable deep link to the existing [Wine Pages playground](https://choonkiatlee.github.io/wines/).

## Installation

### GitHub marketplace (supported clients / managed workspaces)

Add the repository `https://github.com/choonkiatlee/wines` as a plugin marketplace.

- **Codex / desktop:** run `codex plugin marketplace add choonkiatlee/wines`, then select **Wine Tools** in the Plugins Directory and install **Wine Assistant**.
- **Managed ChatGPT workspace:** an admin can open **Admin Console → Plugins → Add → Import marketplace**, enter the repository URL, leave Path empty, and use the default branch (`master`). Authorize GitHub access and configure plugin availability. Workspace marketplaces sync daily or on demand.
- **Personal ChatGPT web:** marketplace import may not be available; use the ZIP instructions below instead.

See [GitHub marketplace import and sync](https://help.openai.com/en/articles/20001504-importing-and-syncing-plugin-marketplaces-from-github) for availability and setup. The [catalog](../../.agents/plugins/marketplace.json) points directly at this directory.

### ZIP (personal ChatGPT web fallback)

1. Download [wine-assistant.zip](https://github.com/choonkiatlee/wines/releases/latest/download/wine-assistant.zip). On ChatGPT web, open **Plugins → Add ZIP file** (if available) and upload the ZIP. Start a chat and select **Wine Assistant**. On mobile, use the same account and plugin picker if available.
2. Add one or more wine-menu photos, bottle-label or shelf-display photos, a PDF, or menu text. Ask: **"Use Wine Assistant to extract the wines and prices, and give me an Open in Pages link."**
3. The skill uses native model extraction and directly creates a URL-encoded JSON link. Python and plugin-side validation are not prerequisites; Pages validates on import. Open the resulting link to prepopulate the current GitHub Pages wine comparer and start enrichment (`autorun=true`).
4. Ask **"Extract only"** to receive the reusable JSON data without a link, or **"Link without autorun"** to prefill the editor for manual review.

**Runtime notes:** ordinary short links can be generated without code execution. The optional Python encoder helps compress long menus; if unavailable, split into smaller plain links. A skills-only plugin is not an MCP tool. For optional review/pre-validation, a link with `autorun=false` imports without enrichment; an actual browser is needed to inspect the validation result.

## Architecture

```text
photos / PDF / pasted menu
    -> one native extraction stage -> WineInput[]
                                  -> V1 DeeplinkDestination (plain URL; optional compression)
                                  -> future ApiDestination (MCP enrichWines)
```

The schema is defined once in `skills/wine-menu/references/input-contract.md`, copied from `choonkiatlee/wines/src/enrichment.ts`; the skill links to it. The output mechanism contains no menu extraction prompts. There is **no deployed MCP server**, API, database, Cloudflare Worker, frontend or Vivino client in the plugin.

## Optional encoder CLI

The default workflow needs no Python. For larger lists the optional Python helper needs Python 3.10+ and only the standard library:

```bash
python3 skills/wine-menu/scripts/deeplink.py < wines.json
python3 skills/wine-menu/scripts/deeplink.py --input wines.json --no-autorun
```

Output is a single JSON object with `url`, `compressed`, and `count`, or a clear nonzero error. The URL format mirrors issue #20: plain `#wines=<percent-encoded JSON>&autorun=true` or gzip/base64url `#z=<...>&autorun=true`. If used, it selects the shortest within the Pages 8k sharing budget and performs its own input checks. This helper is optional; the website handles validation for all links. No sorting/filtering arguments.

## Testing

```bash
python3 -m unittest discover -s skills/wine-menu/tests -v
```

Offline tests check round-trip fidelity, Unicode, punctuation, numeric prices, metadata, 60 wines, 24KB/8KB limits, type/vintage rejection, malicious metadata, CLI behavior, and a mock future API receiving unchanged records. A Node.js test independently decodes gzip/base64url or plain URLSearchParams and JSON. Live website autorun and native photo extraction require an interactive browser/ChatGPT invocation; they are not implied by Python unit-test success.

Manual smoke test after installation: upload two menu images with 5–10 total wines including a vintage, no vintage, GBP/EUR prices, multiple columns and an overlapping photo. Confirm the first-stage extracted JSON has top-level numeric menuPrice values (not metadata.menuPrice) and accurate wine/price associations, then open the generated link, check wine count/price association and observe autorun. Repeat with a 30–60 wine list and validate no truncation.

## Future API

When direct API enrichment is deployed, add an MCP tool `enrichWines(wines: WineInput[])` as a second destination; reuse the `WineInput[]` produced by Stage 1. Preserve original menu prices by input index when choosing candidate matches or sorting display rows. The skill's extraction reference and contract do not change.

## Existing Pages dependencies

GitHub [issue #20](https://github.com/choonkiatlee/wines/issues/20) is closed; `apps/pages/src/deep-link.ts` and the README describe plain/gzip import with autorun. Actual browser CORS/Algolia availability is external to this plugin. URL fragments are not private, even when an installed copy is private.

**Updated Pages schema:** restaurant price must be `menuPrice?: number` at the top level of each wine. A printed `£58` becomes `58`; `£18.50 / 125ml` becomes `18.5` with optional `metadata.serving: "125ml"`. No currency inference, no converted currencies, no string prices and no compatibility shim for legacy `metadata.menuPrice`. The encoder rejects legacy input rather than silently discarding the intended price. With multiple competing prices and no clear single intended value, omit the field and flag the ambiguity. Pages can sort by menu price; the price stays attached to the original input row.

The source repository includes two **synthetic** sample wine-menu photographs in `skills/wine-menu/tests/fixtures/menu-page-1.png` and `menu-page-2.png`, with overlapping Rosé de Saignée entries and a reference JSON file. These are for manual ChatGPT-native extraction testing after activation. They do **not** constitute a successful plugin image-extraction test until the installed plugin has been invoked on them.

## Bottle-label and shelf-photo recognition (v0.1.2)

Upload one bottle, multiple bottles in a display, or multiple overlapping photos. The same Stage 1 emits `WineInput[]` with producer/cuvée, optional vintage/type, and optional numeric `menuPrice` from a confidently matched shelf card. Unpriced bottles are valid. Handwritten tasting notes are not part of a wine's name, and obscured bottles are reported rather than guessed. The same deeplink/API destination boundary remains unchanged.

The repository retains a conservative expected 3-wine JSON fixture; the original reference photograph is not distributed. The third card's numerals were uncertain so its price is intentionally omitted; this is for a future interactive vision smoke test, **not a claimed automated visual recognition pass**.

## Release and update

This directory is the canonical source of the distributable plugin. A manually imported ZIP copy is not automatically updated by GitHub. Managed marketplace installations sync from the source directory independently of ZIP releases.

The [release workflow](../../.github/workflows/wine-assistant-release.yml) validates
the plugin and creates a GitHub release upon changes to this directory or the
workflow on `master`. It can also be dispatched manually from `master`.
Pull requests run the same tests and package check but do not publish.
The build derives the released patch number from the manifest's base patch
plus the workflow run number; the two manifests in the ZIP share that version.
Run numbers may have gaps. The source manifest version is the baseline used for the ZIP and the version advertised by the direct marketplace source. Keep both source manifests in sync; advance their version when making substantive plugin changes. Each release has the stable asset name `wine-assistant.zip`.

To update, download the latest ZIP and use the plugin update/import option in
ChatGPT web where available. An imported copy does not receive automatic updates.
See [OpenAI's plugin help](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt).
