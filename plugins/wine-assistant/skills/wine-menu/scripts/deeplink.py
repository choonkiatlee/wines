#!/usr/bin/env python3
"""WineInput[] (top-level numeric menuPrice) -> validated Pages deeplink. Standard library; no Vivino/API dependencies.

Input: JSON array on stdin or --input FILE.
Output: {"url":"...", "compressed":bool, "count":int} JSON on stdout.
This adapter does NOT extract or enrich wines. It consumes a canonical array.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import json
import math
import re
import sys
from urllib.parse import parse_qs, urlencode, urlsplit

PAGE_URL = 'https://choonkiatlee.github.io/wines/'
MAX_WINES = 60
MAX_JSON_BYTES = 24_000
MAX_INCOMING_FRAGMENT_CHARS = 16_000
MAX_SHARE_URL_CHARS = 8_000
MAX_NAME_LENGTH = 220
MAX_METADATA_ITEMS = 8
MAX_METADATA_KEY_LENGTH = 40
MAX_METADATA_VALUE_LENGTH = 220
TYPES = frozenset(('red', 'white', 'rose', 'sparkling', 'dessert', 'fortified'))
FIELD_NAMES = frozenset(('name', 'year', 'type', 'menuPrice', 'metadata'))
BAD_METADATA_KEYS = frozenset(('constructor', 'prototype', '__proto__'))
METADATA_KEY = re.compile(r'^[A-Za-z][A-Za-z0-9_]*$')


class LinkError(ValueError):
    """Reject malformed or oversize wine input rather than partially serializing."""


def utf16_length(text: str) -> int:
    try:
        return len(text.encode('utf-16-le')) // 2
    except UnicodeEncodeError as exc:
        raise LinkError('Unsupported Unicode surrogate in wine input.') from exc


def compact_json(value: object) -> str:
    try:
        return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    except (TypeError, ValueError, UnicodeEncodeError) as exc:
        raise LinkError('Invalid JSON wine input.') from exc


def validate_wines(value: object) -> list[dict]:
    """Return the Pages-compatible WineInput[] projection, preserving row and metadata order.

    Mirrors apps/pages/src/deep-link.ts parseWineInputs plus explicit rejection of
    unknown top-level fields to prevent the LLM silently losing menu information.
    """
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_WINES:
        raise LinkError('Provide between 1 and 60 wines per list.')
    result: list[dict] = []
    for index, row in enumerate(value, 1):
        where = f'Wine {index}'
        if not isinstance(row, dict):
            raise LinkError(f'{where} must be an object.')
        unknown = set(row) - FIELD_NAMES
        if unknown:
            raise LinkError(f'{where} has unknown fields {sorted(map(str, unknown))}; move menu context into metadata.')
        name = row.get('name')
        if not isinstance(name, str) or not name.strip() or utf16_length(name) > MAX_NAME_LENGTH:
            raise LinkError(f'{where} needs a non-empty name of at most 220 characters.')
        wine: dict = {'name': name.strip()}
        if 'year' in row:
            year = row['year']
            if type(year) is not int or not 1800 <= year <= 2100:
                raise LinkError(f'{where} has an invalid four-digit vintage (1800–2100).')
            wine['year'] = year
        if 'type' in row:
            wine_type = row['type']
            if not isinstance(wine_type, str) or wine_type not in TYPES:
                raise LinkError(f'{where} has an unknown wine type.')
            wine['type'] = wine_type
        if 'menuPrice' in row:
            price = row['menuPrice']
            if (type(price) not in (int, float) or price < 0 or
                (type(price) is int and price > 2**53 - 1)):
                raise LinkError(f'{where} menuPrice must be a non-negative finite number.')
            try:
                if not math.isfinite(price):
                    raise LinkError(f'{where} menuPrice must be a non-negative finite number.')
            except OverflowError as exc:
                raise LinkError(f'{where} menuPrice must be a non-negative finite number.') from exc
            wine['menuPrice'] = price
        if 'metadata' in row:
            meta = row['metadata']
            if not isinstance(meta, dict) or len(meta) > MAX_METADATA_ITEMS:
                raise LinkError(f'{where} metadata must be a flat object with at most 8 fields.')
            clean_meta: dict = {}
            for key, field in meta.items():
                if key == 'menuPrice':
                    raise LinkError(f'{where} metadata.menuPrice is obsolete: use a numeric top-level menuPrice.')
                if (not isinstance(key, str) or len(key) > MAX_METADATA_KEY_LENGTH or
                    not METADATA_KEY.fullmatch(key) or key in BAD_METADATA_KEYS):
                    raise LinkError(f'{where} has an unsupported metadata key.')
                if not (field is None or isinstance(field, (str, bool)) or
                        (type(field) in (int, float) and math.isfinite(field))):
                    raise LinkError(f'{where} has an unsupported metadata value for {key}.')
                if isinstance(field, str) and utf16_length(field) > MAX_METADATA_VALUE_LENGTH:
                    raise LinkError(f'{where} has a metadata value longer than 220 characters for {key}.')
                clean_meta[key] = field
            wine['metadata'] = clean_meta
        result.append(wine)
    serialized = compact_json(result)
    if len(serialized.encode('utf-8')) > MAX_JSON_BYTES:
        raise LinkError('Wine list exceeds the 24 KB decoded JSON limit. Shorten long notes or split the list.')
    return result


def build_link(wines: object, autorun: bool = True) -> dict:
    """Validate WineInput[] and select the shortest supported fragment under 8k chars."""
    if type(autorun) is not bool:
        raise LinkError('autorun must be a boolean.')
    canonical = validate_wines(wines)
    raw = compact_json(canonical)
    params = {'wines': raw}
    if autorun:
        params['autorun'] = 'true'
    plain = PAGE_URL + '#' + urlencode(params)
    packed = base64.urlsafe_b64encode(gzip.compress(raw.encode('utf-8'), compresslevel=9, mtime=0)).decode('ascii').rstrip('=')
    compressed = PAGE_URL + '#z=' + packed + ('&autorun=true' if autorun else '')
    use_compression = len(compressed) < len(plain)
    url = compressed if use_compression else plain
    if len(url) > MAX_SHARE_URL_CHARS:
        raise LinkError(f'Wine link is too long to share reliably ({len(url)} characters). Split the list or shorten menu notes.')
    return {'url': url, 'compressed': use_compression, 'count': len(canonical)}


def decode_link(url: str) -> dict:
    """Test/reference counterpart of Pages readWineLink. No network calls."""
    parsed = urlsplit(url)
    if parsed.scheme != 'https' or parsed.netloc != 'choonkiatlee.github.io' or parsed.path != '/wines/':
        raise LinkError('Unexpected Pages URL.')
    fragment = parsed.fragment
    if len(fragment) + 1 > MAX_INCOMING_FRAGMENT_CHARS:
        raise LinkError('Fragment exceeds Pages input limit.')
    params = parse_qs(fragment, keep_blank_values=True)
    plain, zipped = params.get('wines', []), params.get('z', [])
    if len(plain) + len(zipped) != 1:
        raise LinkError('Wine link must contain exactly one payload.')
    flags = params.get('autorun', [])
    if len(flags) > 1 or (flags and flags[0] not in ('true', 'false')):
        raise LinkError('Invalid autorun value.')
    try:
        if plain:
            raw = plain[0]
        else:
            compressed = zipped[0]
            if not re.fullmatch(r'[A-Za-z0-9_-]+', compressed):
                raise LinkError('Invalid compressed wine encoding.')
            data = base64.urlsafe_b64decode(compressed + '='*((-len(compressed))%4))
            raw_bytes = gzip.decompress(data)
            if len(raw_bytes) > MAX_JSON_BYTES:
                raise LinkError('Decompressed input exceeds 24 KB.')
            raw = raw_bytes.decode('utf-8')
        if len(raw.encode('utf-8')) > MAX_JSON_BYTES:
            raise LinkError('Decoded input exceeds 24 KB.')
        value = json.loads(raw)
    except (ValueError, UnicodeError, EOFError, OSError) as exc:
        raise LinkError('Malformed wine link payload.') from exc
    return {'wines': validate_wines(value), 'autorun': bool(flags and flags[0] == 'true')}


def parse_json_input(text: str) -> object:
    def no_duplicates(pairs):
        data = {}
        for key, value in pairs:
            if key in data:
                raise LinkError(f'Duplicate JSON key: {key}')
            data[key] = value
        return data
    try:
        return json.loads(text, object_pairs_hook=no_duplicates, parse_constant=lambda x: (_ for _ in ()).throw(LinkError(f'Invalid JSON number: {x}')))
    except json.JSONDecodeError as exc:
        raise LinkError(f'Invalid JSON: {exc.msg}') from exc


def main() -> int:
    parser = argparse.ArgumentParser(description='Convert canonical WineInput[] JSON to a Pages deeplink.')
    parser.add_argument('--input', help='Read canonical JSON from a UTF-8 file, instead of stdin.')
    parser.add_argument('--no-autorun', action='store_true', help='Prefill Pages without automatically enriching.')
    args = parser.parse_args()
    try:
        if args.input:
            with open(args.input, encoding='utf-8') as fp:
                source = fp.read()
        else:
            source = sys.stdin.read()
        output = build_link(parse_json_input(source), not args.no_autorun)
        print(compact_json(output))
        return 0
    except (LinkError, OSError) as exc:
        print('Wine Assistant error: ' + str(exc), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
